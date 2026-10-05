# 3. Pure nonlinear MPC

[Español](es/3_mpc.md) · [Back to README](../README.md)

Code: [`mpc_nonlinear.py`](../src/components/controllers/mpc_nonlinear.py) ·
Simulation: [`mpc_tracking.py`](../src/simulations/mpc_tracking/mpc_tracking.py)

![Pure MPC](gifs/mpc_tracking.gif)

This example was built to understand how a full MPC behaves when it controls steering
and acceleration at the same time, with explicit constraints.

## 3.1 Optimal control problem

Prediction model: the nonlinear kinematic bicycle (section 1.2), discretised with Euler,
$\mathbf{x}_{k+1} = \mathbf{x}_k + T_s f(\mathbf{x}_k,\mathbf{u}_k)$, with $\mathbf{x}=[x,y,\psi,v]$ and $\mathbf{u}=[\delta,a]$.

$$
\begin{aligned}
\min_{\mathbf{X},\mathbf{U}}\ \sum_{k=0}^{N-1}\ & Q_{p}\big[(x_k-x^{ref}_k)^2+(y_k-y^{ref}_k)^2\big]
 + Q_\psi\,\mathrm{wrap}(\psi_k-\psi^{ref}_k)^2 + Q_v (v_k-v^{ref}_k)^2 \\
 & + R_\delta\,\delta_k^2 + R_a\,a_k^2
 + R_{\Delta\delta}(\delta_k-\delta_{k-1})^2 + R_{\Delta a}(a_k-a_{k-1})^2 \\
\text{s.t.}\quad & \mathbf{x}_0 = \mathbf{x}(t),\quad \mathbf{x}_{k+1} = \mathbf{x}_k + T_s f(\mathbf{x}_k,\mathbf{u}_k) \\
& |\delta_k| \le 0.52,\quad \eta\,\tau_{min} \le a_k \le \eta\,\tau_{max},\quad 0 \le v_k \le 0.55
\end{aligned}
$$

| Parameter | Value |
|---|---|
| Horizon $N$ / step $T_s$ | 12 / 50 ms (0.6 s preview) |
| $Q_p,\ Q_\psi,\ Q_v$ | 4.5, 2.0, 6.0 |
| $R_\delta,\ R_a$ | 1.0, 0.05 |
| $R_{\Delta\delta},\ R_{\Delta a}$ | 8.0, 6.0 |
| $\tau_{min},\ \tau_{max}$ | −0.020, 0.012 N·m ($\eta = 115.6$) |

For $k=0$, $\mathbf{u}_{k-1}$ is the input actually applied at the previous solve.

The problem is built symbolically with **CasADi** and solved with **IPOPT**.

### Local Jacobians

Unlike the LQR, there are no fixed $A, B$ matrices. There are local ones, valid around the
operating point of each of the $N$ steps:

$$
A_c(\mathbf{x},\mathbf{u})=\frac{\partial f}{\partial \mathbf{x}}=
\begin{bmatrix}0&0&-v\sin\psi&\cos\psi\\0&0&v\cos\psi&\sin\psi\\0&0&0&\tan\delta/L\\0&0&0&0\end{bmatrix},\qquad
B_c(\mathbf{x},\mathbf{u})=\frac{\partial f}{\partial \mathbf{u}}=
\begin{bmatrix}0&0\\0&0\\ v\sec^2\delta/L&0\\0&1\end{bmatrix}
$$

CasADi computes them (and the Hessians) exactly by algorithmic differentiation every time
IPOPT needs them.

### Decision variables, parameters and constraints

* **Decision vector**: $\mathbf{z} = [\mathrm{vec}(X);\ \mathrm{vec}(U)] \in \mathbb{R}^{4(N+1)+2N}$, i.e. $\mathbb{R}^{76}$ for
  $N = 12$. CasADi stacks column-major, so the solution is reshaped with
  `numpy.reshape(..., order='F')`. NumPy's default row-major order would scramble the data
  silently.
* **Parameters** (fixed for one solve): $P = [x_0, y_0, \psi_0, v_0;\ \delta_{prev}, a_{prev};\ \mathbf{r}_0 \dots \mathbf{r}_{N-1}] \in \mathbb{R}^{54}$.
  The previous input is a parameter because the first rate term compares $\mathbf{u}_0$ with an
  input that was already applied and cannot change. The problem structure does not change
  between solves, so CasADi builds it once and only $P$ changes.
* **Multiple shooting**: $X$ and $U$ are both free, and the dynamics are imposed as
  $4(N+1) = 52$ equality constraints $g(\mathbf{z}; P) = 0$. Single shooting would substitute the
  states recursively into the cost and give badly conditioned derivatives for a strongly
  nonlinear model.
* **Box bounds** on the 76 components: $0 \le v \le v_{max}$, $|\delta| \le 0.52$,
  $\eta\tau_{min} \le a \le \eta\tau_{max}$. The MPC never plans something the motor cannot deliver.

In compact form, with $\bar Q = I_N \otimes Q$, $\bar R = I_N \otimes R$ and $D$ the block-bidiagonal
difference matrix ($\Delta U = D\bar{\mathbf{u}}$, $\bar{\mathbf{u}} = [\mathbf{u}_{prev}; \mathbf{u}_0; \dots]$):

$$
J(\mathbf{z}) = (\bar{\mathbf{x}}-\bar{\mathbf{r}})^T\bar Q(\bar{\mathbf{x}}-\bar{\mathbf{r}}) + \bar{\mathbf{u}}^T\bar R\,\bar{\mathbf{u}} + (D\bar{\mathbf{u}})^T\bar R_\Delta(D\bar{\mathbf{u}})
$$

With a linear model this would be a QP with a closed-form solution, which is exactly what the
speed MPC of the cascade exploits. Here the model is nonlinear, so it is a **non-convex** NLP.
Only a local optimum is guaranteed, which is enough in practice thanks to the warm start.

### IPOPT

IPOPT is an interior-point method. It adds the bounds to the cost through a logarithmic
barrier, $J_\mu(\mathbf{z}) = J(\mathbf{z}) - \mu\sum_j[\ln(z_j - z_{j,min}) + \ln(z_{j,max} - z_j)]$, and
reduces $\mu$ progressively. At each iteration it linearises the KKT conditions and solves a
Newton system of size $(76+52)\times(76+52) = 128 \times 128$.

## 3.2 Implementation details

* **Rate penalties.** Without the $\Delta u$ terms, plans like "accelerate now, brake later"
  and the opposite have almost the same cost, and the solver switches between them at
  every call (bang-bang chattering of the torque).
* **Shifted warm start.** The previous solution is shifted one step (drop $k=0$, repeat
  the last step) before being used as the initial guess.
* **Decimation + zero-order hold.** IPOPT cannot run at 500 Hz, so the MPC is solved
  every 25 physics steps ($T_s = 50$ ms) and the command is held in between.
* **Horizon spacing.** The reference points are spaced
  $\max(v, 0.30)\,T_s$ metres of arc apart. With the measured speed alone, the horizon
  would shrink exactly when the car slows down for a tight curve.
* **Torque conversion and safety.** $\tau = a/\eta$, followed by a low-pass filter. Steering
  goes through a slew-rate limiter (3°/solve) and a low-pass filter. A watchdog applies full
  braking above 0.70 m/s, independently of the model.

## 3.3 What we learned

* The MPC uses the speed profile well: it slows down before the tight lobes and speeds up
  on the flatter sections, all within the actuator limits.
* The lateral error is larger and periodic (worst-lap RMS ≈ 2.1 cm). The car runs slightly
  outside the reference on each lobe, which is consistent with plant–model mismatch: the
  model is kinematic and the plant has a servo with finite stiffness and tyre contact
  dynamics.
* One nonlinear program per control step is computationally heavy: about 5.4 ms per solve on
  the original test machine and about 2.6 ms on the machine used for [results](5_results.md).
  It is only feasible because it runs at 20 Hz instead of the 500 Hz of the contact physics.
  That motivates splitting the problem.
