# 4. Cascade control: MPC (speed) + LQR (steering)

[Español](es/4_cascada.md) · [Back to README](../README.md)

Code: [`mpc_speed.py`](../src/components/controllers/mpc_speed.py),
[`lqi_steering.py`](../src/components/controllers/lqi_steering.py) ·
Simulation: [`cascade_mpc_lqr.py`](../src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py)

![Cascade MPC + LQR](gifs/cascade_mpc_lqr.gif)

## 4.1 Architecture

The tracking problem is split into a slow longitudinal loop and a fast lateral loop:

```mermaid
flowchart LR
    P[Reference path<br/>+ speed profile] --> MPC
    P --> LQR
    subgraph Outer loop - 50 Hz
      MPC[Speed MPC<br/>closed form]
    end
    subgraph Inner loop - 500 Hz
      LQR[LQI steering<br/>gain-scheduled]
    end
    MPC -- torque tau --> CAR[(MuJoCo<br/>Ackermann car)]
    LQR -- steering delta --> CAR
    CAR -- "x, y, psi, v" --> MPC
    CAR -- "x, y, psi, v" --> LQR
```

* **Outer loop** – a linear MPC on the speed alone, solved in closed form every 10
  physics steps ($T_s = 20$ ms).
* **Inner loop** – an LQI (LQR + integral action) on lateral and heading errors, every
  physics step (2 ms), with its gain scheduled on the measured speed.

**Why split.** Steering and speed do not need the same tool. The steering loop must run as
fast as possible for stability and does not need to plan ahead: a heading error has to be
corrected with the same urgency whatever comes next. The speed loop does benefit from
anticipation, because braking before a curve takes time and distance, and its dynamics are
almost linear with a single state. The two loops are independent from the start, each with its
own state vector, reference, matrices and solution. Mathematically they are two different control
systems that only share the sensors.

## 4.2 Outer loop: speed MPC in closed form

Longitudinal model: $v_{k+1} = v_k + b\,u_k$, with $b = \eta T_s$ and $\eta = 260.8$.

$$
\min_{U}\ \sum_{k=0}^{N-1} q_v\,(v_{k+1}-v^{ref}_k)^2 + r_u\,u_k^2,\qquad u_{min}\le u_k\le u_{max}
$$

Stacking the predictions $V = S_x v_0 + S_u U$, with $S_x = \mathbf{1}$ and $S_u$ a lower-triangular
matrix whose entries are all $b$, the unconstrained optimum is

$$
U^* = -\underbrace{(S_u^TQS_u+R)^{-1}S_u^TQ}_{M}\,(S_xv_0 - V^{ref})
$$

$M$ is computed **once**, so each update is a matrix–vector product, more than 100 times
faster than an iterative solver. The bounds ($-0.015 \le u \le 0.050$ N·m) are applied by
clipping, which is exact while unsaturated. Only $u_0$ is applied (receding horizon),
after a low-pass filter.

Before solving, the reference over the horizon is limited by Coulomb friction:

$$
v^{ref}_k \leftarrow \min\!\left(v^{ref}_k,\ \sqrt{\mu_s g/\kappa_k}\right),\qquad \mu_s = 0.8
$$

Parameters: $N = 10$ (0.2 s), $q_v = 10$, $r_u = 0.1$. The horizon points are spaced
$v\,T_s$ metres of arc apart, so the spatial preview matches the time assumed by the model.

This is a least-squares problem, not a Riccati equation. With a finite horizon there is no
"rest of eternity" to make consistent with itself, so setting $\partial J/\partial U = 0$ gives $U^*$
directly, with no extra unknown such as $P$.

## 4.3 Inner loop: gain-scheduled LQI steering

The lateral loop only decides steering, so $e_x$ and $e_v$ of the pure LQR are not part of it.
Instead it adds the **integral** of the lateral error. The error is measured with respect to a
target point $\mathbf{p}_{tgt}$, and the path heading comes from a point $\mathbf{p}_{next}$ further ahead:

$$
\psi_{path} = \mathrm{atan2}(y_{next}-y_{tgt},\ x_{next}-x_{tgt}),\quad
e_{lat} = -\sin\psi\,dx + \cos\psi\,dy,\quad
e_{yaw} = \mathrm{wrap}(\psi_{path}-\psi)
$$

Nonlinear error dynamics on a path of curvature $\kappa$:

$$
\dot e_{lat} = v\sin e_{yaw},\qquad
\dot e_{yaw} = \frac{v}{L}\tan\delta - \kappa v,\qquad
\dot e_{int} = e_{lat}
$$

The term $-\kappa v$ appears because the reference heading itself rotates at exactly $\kappa v$
as the car advances; that is the definition of curvature. It is treated as a known external
input, not as part of $A$ or $B$. Linearising at $e_{yaw} = 0$, $\delta = 0$ with the **measured**
speed $v$ (not a fixed $v_{ref}$ as in the pure LQR) gives the augmented model:

$$
\mathbf{x} = \begin{bmatrix} e_{lat} & e_\psi & \textstyle\int e_{lat}\,dt \end{bmatrix}^T,\qquad
A=\begin{bmatrix}1&\Delta t\,v&0\\0&1&0\\ \Delta t&0&1\end{bmatrix},\qquad
B=\begin{bmatrix}0\\ \Delta t\,v/L\\ 0\end{bmatrix}
$$

$Q = \operatorname{diag}(200,\,20,\,40)$, $R = 1$, $\Delta t = 2$ ms. The control law is

$$
\delta = \operatorname{sat}\Big(K(\hat v)\,\mathbf{x} + \underbrace{\arctan(L\kappa)}_{\text{feed-forward}}\Big)
$$

followed by the smoothing stage described below.

**Where the feed-forward comes from.** $\delta_{ff}$ is not given by Riccati. It is the exact solution
of the $\dot e_{yaw}$ equation for "constant curvature, zero error, stay there"
($\dot e_{yaw} = 0$, $e_{yaw} = 0$):

$$
0 = \frac{v}{L}\tan\delta_{ff} - \kappa v \ \Longrightarrow\ \delta_{ff} = \arctan(L\kappa)
$$

$K\mathbf{x}$ **corrects** errors that already happened, and $\delta_{ff}$ **anticipates** the curve even
when the error is exactly zero.

**Why a third weight $Q_i$.** Without $e_{int}$ the controller is purely proportional. Any
persistent effect the model does not capture (tyre slip, a small geometric mismatch) would
leave a constant residual error. Penalising $e_{int}$ makes the controller remember that it has
been off to the same side for a while, like the I term of a PID, but inside the LQR's optimal
framework.

| Feature | Why |
|---|---|
| **Offline gain table** $K(v)$, $v \in [0.05, 0.6]$ m/s every 0.01 m/s, linear interpolation with low-pass-filtered speed $\hat v$ | Solving the DARE every 2 ms with a noisy speed made $K$ jump between steps, and those jumps reached the wheels |
| **Integral action** with anti-windup (clamp ±0.15) | Removes steady-state lateral error caused by model mismatch (tyre slip, wheelbase error…) |
| **Integral decay** (×0.25) when the curvature changes sign | Prevents carrying the bias of one lobe into the next one, which turns the other way |
| **Feed-forward** $\arctan(L\kappa)$ | The steady-state steering for the local curvature, so feedback only corrects errors |
| **Slew-rate limiter + low-pass filter, scheduled by $\lvert\kappa\rvert$** | 3°/step and $\alpha = 0.35$ on low curvature, up to 9°/step and $\alpha = 0.70$ on tight curves, so the filter lag is not paid where steering is most urgent |

## 4.4 Curvature-adaptive look-ahead

The look-ahead distance (in metres of arc) is interpolated between 0.05 m on low
curvature and 0.025 m on tight curves ($\lvert\kappa\rvert \ge 3$ m⁻¹). A long look-ahead on a tight curve
points at a part of the path that is already straightening, which is the classic
corner-cutting mechanism. The heading reference uses a second point at
$3\times$ the look-ahead distance.

## 4.5 The two loops side by side

| Step | Inner loop (LQI) | Outer loop (linear MPC) |
|---|---|---|
| State | $(e_{lat}, e_{yaw}, e_{int})$, 3 components | $v$, scalar |
| Reference | rotation into the local frame | direct scalar subtraction |
| Matrices | $A$ (3×3), $B$ (3×1) | $A = 1$, $B = \eta$ |
| Linearisation | needed (Jacobian) | not needed, already linear |
| Discretisation | Euler | Euler |
| Cost horizon | infinite | finite ($N = 10$) |
| Solution method | Riccati equation | direct least squares |
| Result | gain table $K(v)$ | constant matrix $M$ |
| Extra correction | feed-forward $\delta_{ff}$ | traction limit |

Both loops solve the same kind of problem (a quadratic cost of error and effort, subject to
linear dynamics), with a different horizon. That single design choice is why one needs Riccati
and the other direct least squares. They are not two different theories but the same
linear-quadratic optimal control applied over two time scopes, each chosen to fit what the
loop controls.

## 4.6 Timing summary

| Loop | Period | Computation per update |
|---|---|---|
| Physics (MuJoCo) | 2 ms | RK4 step |
| LQI steering | 2 ms | table interpolation + 2 filters |
| Speed MPC | 20 ms | one 10×10 matrix–vector product |

Measured on a desktop CPU (see [results](5_results.md)): about 0.08 ms of controller time
per physics step for the cascade, against about 2.6 ms per IPOPT solve for the pure
nonlinear MPC. The cascade needs only fixed-size linear algebra, with no iterative
solver, so it is the better candidate for an embedded target.
