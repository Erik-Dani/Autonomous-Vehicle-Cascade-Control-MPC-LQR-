# 2. Pure LQR (4-state MIMO)

[Español](es/2_lqr.md) · [Back to README](../README.md)

Code: [`lqr_mimo.py`](../src/components/controllers/lqr_mimo.py) ·
Simulation: [`lqr_tracking.py`](../src/simulations/lqr_tracking/lqr_tracking.py)

![Pure LQR](gifs/lqr_tracking.gif)

This example was built to understand how a single LQR behaves when it has to handle
**both** steering and speed.

## 2.1 Error model

The error state is expressed in the vehicle frame with respect to a look-ahead point of
the path:

$$
\mathbf{x} = \begin{bmatrix} e_x & e_y & e_\psi & e_v \end{bmatrix}^T,\qquad
\mathbf{u} = \begin{bmatrix} \delta & \tau \end{bmatrix}^T
$$

**Why an error state and not the absolute state.** The LQR needs to linearise about an
equilibrium point. The absolute state $(x, y, \psi, v)$ is never in equilibrium while the car moves,
since $x$ and $y$ keep growing even when tracking is perfect. The error with respect to the
reference does have a natural equilibrium: it is zero whenever the car follows the path,
no matter how far it has travelled.

The position error is rotated into the vehicle frame:

$$
\begin{pmatrix} e_x \\ e_y \end{pmatrix} =
\begin{pmatrix} \cos\psi & \sin\psi \\ -\sin\psi & \cos\psi \end{pmatrix}
\begin{pmatrix} x_{ref}-x \\ y_{ref}-y \end{pmatrix},\qquad
e_\psi = \mathrm{wrap}(\psi_{ref}-\psi),\qquad e_v = v_{ref}-v
$$

Without approximation, and writing $\psi = e_\psi$ and $v = v_{ref} + e_v$ with respect to a straight
reference, the error dynamics are

$$
\dot e_x = (v_{ref}+e_v)\cos e_\psi - v_{ref},\qquad
\dot e_y = (v_{ref}+e_v)\sin e_\psi,\qquad
\dot e_\psi = \frac{v_{ref}+e_v}{L}\tan\delta,\qquad
\dot e_v = \eta\,\tau
$$

The Jacobian at the operating point of perfect tracking ($e_\psi = 0$, $e_v = 0$, $\delta = 0$) gives:

$$
A_c=\begin{bmatrix}0&0&0&1\\0&0&v_{ref}&0\\0&0&0&0\\0&0&0&0\end{bmatrix},\qquad
B_c=\begin{bmatrix}0&0\\0&0\\ v_{ref}/L&0\\0&\eta\end{bmatrix}
$$

Forward-Euler discretisation with $\Delta t = 0.02$ s: $A_d = I + A_c\Delta t$, $B_d = B_c\Delta t$.

## 2.2 Optimal gain

$$
J=\sum_{k=0}^{\infty}\mathbf{x}_k^TQ\mathbf{x}_k+\mathbf{u}_k^TR\mathbf{u}_k,\qquad
Q=\operatorname{diag}(12,\,35,\,15,\,1),\quad R=\operatorname{diag}(12,\,9)
$$

**Derivation in three steps.**

1. Propose a quadratic optimal cost-to-go, $V(\mathbf{x}) = \mathbf{x}^TP\mathbf{x}$.
2. Substitute it in the Bellman equation,
   $V(\mathbf{x}_k) = \min_{\mathbf{u}_k}\big[\mathbf{x}_k^TQ\mathbf{x}_k + \mathbf{u}_k^TR\mathbf{u}_k + V(A_d\mathbf{x}_k + B_d\mathbf{u}_k)\big]$,
   and set the derivative with respect to $\mathbf{u}_k$ to zero. This gives
   $\mathbf{u}_k^* = -K\mathbf{x}_k$, with

$$
K=(R+B_d^TPB_d)^{-1}B_d^TPA_d
$$

3. Require consistency with the proposed form. This gives the discrete algebraic Riccati
   equation (DARE), solved numerically with `scipy.linalg.solve_discrete_are`:

$$
P = Q + A_d^TPA_d - A_d^TPB_d(R+B_d^TPB_d)^{-1}B_d^TPA_d
$$

**Numerical result** for $v_{ref} = 0.5$ m/s, $L = 0.07$ m, $\eta = 8$, $\Delta t = 0.02$ s
(checked by `test_lqr_gain_matches_derivation_document`):

$$
K = \begin{pmatrix} 0 & 1.565 & 1.135 & 0 \\ 1.098 & 0 & 0 & 0.623 \end{pmatrix}
$$

The structure is decoupled: steering only reacts to $e_y$ and $e_\psi$, and torque only to $e_x$ and $e_v$.

The gain is cached and the DARE is solved again only when $v_{ref}$ changes by more than
0.01 m/s.

**Sign convention.** The regulator state is $\mathbf{x} = \text{actual} - \text{reference}$ and
$\mathbf{u}^* = -K\mathbf{x}$. The code builds $\text{error} = \text{reference}-\text{actual} = -\mathbf{x}$, so it applies
$\mathbf{u} = +K\,\text{error}$. The unit test `test_lqr_steers_towards_reference_on_the_left` checks
that a reference on the left produces $\delta > 0$.

## 2.3 Loop

Every physics step (2 ms):

1. Rear-axle pose, nearest point (windowed search).
2. Target point 0.05 m of arc ahead, heading from a second point 0.02 m further.
3. $[\delta, \tau] = K\,\text{error}$.
4. $\delta$ clipped to $\pm 20°$ and low-pass filtered ($\delta_k = 0.65\,\delta_{k-1} + 0.35\,\delta$).
   $\tau$ clipped to $\pm 0.08$ N·m.

Constant speed reference: 0.5 m/s.

## 2.4 What we learned

* A single MIMO LQR tracks the figure-eight very closely at constant speed (worst-lap RMS
  ≈ 0.2 cm in 120 s, see [results](5_results.md)).
* The speed channel uses $\eta = 8$, far from the identified $\approx 260.8$. As a result the
  car cruises at about 0.6 m/s instead of the 0.5 m/s reference, a steady-state speed error
  that a purely proportional law cannot remove. Even so, the lateral tracking is the best of
  the three. At least on this course, lateral tracking is less sensitive to a miscalibrated
  $\eta$ than expected.
* There is no way to impose actuator limits or a speed profile that anticipates the curves.
  That motivates the MPC.
