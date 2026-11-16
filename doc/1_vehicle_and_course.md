# 1. Vehicle model and reference course

[Español](es/1_vehiculo_y_pista.md) · [Back to README](../README.md)

## 1.1 MuJoCo plant

The plant is a small Ackermann car described in [`models/ackermann_car.xml`](../models/ackermann_car.xml),
simulated with MuJoCo (RK4 integrator, $\Delta t_{sim} = 2$ ms, i.e. 500 Hz).

| Item | Value |
|---|---|
| Chassis | box 90 x 50 x 10 mm, 0.32 kg |
| Wheelbase $L$ | 0.070 m (axles at $\pm 0.035$ m from the chassis origin) |
| Wheels | radius 15 mm, friction 0.8 |
| Steering | 2 position servos (SG90-like), $kp = 0.6$, range $\pm 0.52$ rad ($\pm 30°$) |
| Traction | 2 torque motors on the rear wheels, range $\pm 0.098$ N·m |
| Sensors | IMU (accelerometer + gyro), rear-wheel encoder (AS5600-like) |

Control vector sent every physics step:

```
ctrl = [delta_left, delta_right, tau_left, tau_right]   # same delta on both servos, same tau on both motors
```

## 1.2 Kinematic bicycle model

The real car has Ackermann geometry: the two front wheels steer at slightly different
angles so that all four wheels roll around the same instantaneous centre of rotation.
Modelling the four wheels explicitly would mean handling two steering angles and would make
the linearisation needed by the LQR and the LQI much harder. At the speeds of this project
(below 1 m/s) it would not improve accuracy noticeably. The two front wheels are therefore
collapsed into a single virtual wheel with one steering angle $\delta$. The servos receive the
same $\delta$ on both wheels, with no differential Ackermann correction, which is consistent with
this simplification.

All controllers use the kinematic bicycle model referenced to the **rear axle**:

$$
\dot x = v\cos\psi,\qquad
\dot y = v\sin\psi,\qquad
\dot\psi = \frac{v}{L}\tan\delta,\qquad
\dot v = a
$$

MuJoCo's free joint gives the pose of the chassis origin, which is the mid-point between
axles. It is therefore translated to the rear axle before being used by any controller
([`mujoco_car.rear_axle_pose`](../src/components/vehicle/mujoco_car.py)):

$$
x_r = x_{cg} - l_r\cos\psi,\qquad y_r = y_{cg} - l_r\sin\psi,\qquad l_r = 0.035\ \text{m}
$$

Where the yaw-rate equation comes from: at constant $\delta$ the virtual wheel traces a circle of
radius $R = L/\tan\delta$ around the instantaneous centre of rotation, so
$\dot\psi = v/R = (v/L)\tan\delta$. The model is valid as long as there is no significant lateral
slip, which is reasonable at these speeds and curve radii.

### Torque-to-acceleration gain $\eta$

The actuator is a torque motor, but the models are written in terms of longitudinal
acceleration. The link is a single empirical gain:

$$
a = \eta\,\tau
$$

$\eta$ was identified by applying torque to the MuJoCo model and measuring the resulting
acceleration. Its history explains why the examples use different values:

1. **$\eta = 8.0$**: inherited design value, never verified against the physics.
2. **$\eta \approx 115.6$**: first calibration. It drove the car at 9–13 m/s with sustained torque,
   15 to 20 times above the real operating range. In that regime MuJoCo's contact model stops
   dissipating energy correctly: after cutting the torque the measured speed *kept increasing*,
   which gave a physically impossible negative drag coefficient.
3. **$\eta \approx 260.8$**: recalibration inside the real range (0.05–0.6 m/s), with small torques
   and short measurement windows. Dispersion between measurements is below 0.2 %, and no drag
   term is needed: a coast-down test in that range showed practically constant speed after the
   torque was cut.

The procedure of step 3 is implemented in
[`calibrate_eta.py`](../src/simulations/calibrate_eta/calibrate_eta.py), which gives
$\eta \approx 261.2$ with a dispersion of 0.18 % (within 0.2 % of the reported 260.8).

| Example | $\eta$ in the code |
|---|---|
| Pure LQR | 8.0 (not recalibrated) |
| Pure MPC | 115.6 |
| Cascade | 260.8 |

> **Note.** The pure MPC was not recalibrated: the final script `main_simulation_MPC_Vm.py`,
> which this repository reproduces exactly, uses `ETA = 115.6`. Only the cascade uses the
> recalibrated value. The value can be changed in
> [`mpc_tracking.py`](../src/simulations/mpc_tracking/mpc_tracking.py).

## 1.3 Reference course: figure-eight

The path is a lemniscate of Bernoulli ([`figure_eight.py`](../src/components/course/figure_eight.py)):

$$
x(t) = \frac{a\cos t}{1+\sin^2 t},\qquad
y(t) = \frac{a\sin t\cos t}{1+\sin^2 t},\qquad t\in[0,2\pi]
$$

It has no truly straight segments, the curvature changes sign at the central crossing,
and the crossing itself is a trap for a naive nearest-point search.

| Example | Points | Scale $a$ | Direction |
|---|---|---|---|
| Pure LQR | 400 | 1.4 | reversed |
| Pure MPC | 400 | 1.3 | mirrored in $y$ |
| Cascade | 900 | 1.3 | reversed, starting at the rightmost point |

### Other courses

Besides the figure-eight, [`tracks.py`](../src/components/course/tracks.py) generates two more
closed courses, selected with `track.shape`:

* **Circle** (`circle`) of radius $R$: constant curvature $\kappa = 1/R$. It shows the steady-state
  error (an offset that does not vanish) and the effect of the LQI integral.
* **Wavy oval** (`wavy_oval`): an ellipse with semi-axes $a_x, a_y$ plus a sinusoidal wave along
  its normal $\hat{n}(s)$, spread evenly over the arc length $s \in [0, P)$:

$$
\mathbf{p}(s) = \mathbf{e}(s) + A \sin\!\left(\frac{2\pi n s}{P}\right)\hat{n}(s),
$$

  with $n$ waves (an integer, so the course closes) of amplitude $A$. It produces quick,
  consecutive changes of direction.

All courses are resampled with equally spaced points, and a course whose tightest curve has a
radius below 15 cm is rejected: the minimum turning radius of the car is
$L/\tan\delta_{\max} = 0.07/\tan(0.52) \approx 0.12$ m. With the default values ($R = 0.8$ m;
$a_x = 1.4$ m, $a_y = 0.9$ m, $n = 8$, $A = 0.05$ m), the minimum radius is 0.80 m on the circle,
0.29 m on the wavy oval and 0.43 m on the cascade's figure-eight. The controller parameters were
tuned on the figure-eight.

## 1.4 Path utilities

All helpers live in [`path_tools.py`](../src/components/course/path_tools.py).

**Arc length and look-ahead by distance.** The points of the lemniscate are evenly spaced in
the parameter $t$, not along the curve, so "$n$ points ahead" means a different
physical distance at different places. Every look-ahead is therefore measured in metres of
arc: $s_i = \sum_{j<i}\lVert p_{j+1}-p_j\rVert$ and the target is the first index with
$s \ge s_{near} + d$ (wrapping around the closed path).

**Windowed nearest point.** The nearest index is searched only within $\pm 15$ points
of the previous one, so the vehicle never "jumps" to the other branch at the crossing.

**Curvature.** Unsigned curvature from the circumcircle of points $(i-2, i, i+2)$:

$$
\kappa_i = \frac{4A}{abc + 10^{-6}}
$$

where $A$ is the triangle area and $a,b,c$ its sides.

> **Known limitation.** With dense sampling (900 points) the product $abc$ is of order
> $10^{-6}$, so the regularisation term is no longer negligible. On the cascade course the
> peak curvature is underestimated by about 18 % (2.13 vs. 2.31 m⁻¹). The controllers were
> tuned with this estimate, so it is kept as is for reproducibility. A unit test documents
> it (`test_curvature_regularisation_bias_on_dense_paths`).

**Speed profile.** Reference speed decreasing with curvature:

$$
v_{ref,i} = \operatorname{clip}\!\left(\frac{v_{max}}{1 + c\,\kappa_i},\ v_{min},\ v_{max}\right)
$$

(cascade: $v_{max}=0.38$, $v_{min}=0.20$, $c=0.9$; pure MPC: $0.45$, $0.15$, $0.4$; pure
LQR uses a constant 0.5 m/s).

## 1.5 Shared error metric

To make the three examples comparable, all of them report the same signed cross-track
error, measured at the rear axle with respect to the **nearest** path point and projected
on the vehicle's lateral axis:

$$
e_{lat} = -\sin\psi\,(x_{p}-x_r) + \cos\psi\,(y_{p}-y_r)
$$

(positive when the path is to the left of the car). A lap is counted with an arc-length
*odometer*, only once the car has actually travelled one track length. The RMS of
$e_{lat}$ is computed per lap, and the worst lap is plotted
([`LapTracker`](../src/components/course/path_tools.py)).
