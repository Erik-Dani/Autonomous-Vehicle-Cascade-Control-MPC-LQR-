# 5. Results

[Español](es/5_resultados.md) · [Back to README](../README.md)

Generated with

```bash
python src/simulations/compare_controllers.py --time 120
```

All three controllers are evaluated with the **same metric**: the signed cross-track error
at the rear axle with respect to the nearest path point, RMS per lap (see section 1.5).
120 s of simulated time per controller, MuJoCo 3.x, physics step 2 ms.

![Comparison](figures/comparison.png)

| Controller | Laps in 120 s | Mean lap RMS [cm] | Worst lap RMS [cm] | Max \|e_lat\| [cm] | Mean speed [m/s] |
|---|---|---|---|---|---|
| Pure LQR | 9 | 0.181 | 0.210 | 0.590 | 0.606 |
| Pure MPC | 5 | 2.050 | 2.146 | 3.152 | 0.298 |
| Cascade MPC + LQR | 3 | 1.370 | 1.437 | 3.194 | 0.222 |

(The raw numbers are in [`figures/results.json`](figures/results.json).)

Controller computation time, measured over 20 s of simulation on a desktop CPU:

| Controller | Mean time per physics step | Notes |
|---|---|---|
| Pure LQR | 0.04 ms | gain cached, DARE re-solved only when $v_{ref}$ changes |
| Pure MPC | 0.10 ms (≈ 2.6 ms per IPOPT solve, 1 solve every 25 steps) | nonlinear program |
| Cascade MPC + LQR | 0.08 ms | table interpolation + one 10×10 product every 10 steps |

## Worst laps

| Pure LQR | Pure MPC | Cascade MPC + LQR |
|---|---|---|
| ![](figures/worst_lap_lqr.png) | ![](figures/worst_lap_mpc.png) | ![](figures/worst_lap_mpc_lqr.png) |

## Effect of the corrections

The first run showed the pure LQR far ahead of the other two controllers. Before accepting that,
the difference was investigated. The problems found led to a set of corrections, mostly in the
shared module `Lcontrollers.py` (now `mpc_speed.py` and `lqi_steering.py`):

* recalibrated $\eta \approx 260.8$ (section 1.2);
* curvature-adaptive look-ahead;
* curvature-scheduled smoothing filters;
* integral decay at the inflection points;
* denser course (400 to 900 points).

Worst-lap RMS reported in the [derivation document](LQR_MPC_Cascada_desarrollo_matematico.pdf),
table 3:

| | Pure LQR | Pure MPC | Cascade |
|---|---|---|---|
| Before the corrections [cm] | 0.180 | 2.087 | 2.355 |
| After the corrections [cm] | 0.180 (unchanged) | 1.856 | 1.455 |
| Relative improvement | – | 11.1 % | 38.2 % |

The values after the corrections match those of this repository for the first lap: 0.168 cm
(lap 1) / 0.180 (lap 2) for the LQR, 1.856 cm for the MPC and 1.349–1.437 cm for the cascade.
Small differences in the cascade come from the run length and the MuJoCo version.

## The three controllers side by side

| | Pure LQR | Pure MPC | Cascade |
|---|---|---|---|
| States | 4 $(e_x, e_y, e_\psi, e_v)$ | 4 $(x, y, \psi, v)$ | LQI: 3 / speed MPC: 1 |
| Horizon | infinite | finite ($N = 12$) | LQI: infinite / MPC: $N = 10$ |
| Linearisation | yes (once, fixed point) | no (full nonlinear model) | LQI: yes, at the measured $v$ / MPC: not needed |
| Physical constraints | not natively | yes, explicit | yes (clipping + traction limit) |
| Solution method | Riccati | NLP (IPOPT) | Riccati (LQI) + least squares (MPC) |
| Cost per step | very low | high | very low |
| Anticipates curves | not natively | yes, natively | yes (speed only) |
| Guaranteed smoothness | no (external filters) | yes (rate penalty) | yes (gain scheduling + filters / traction clipping) |

## Reading the results

* **The scenarios are not identical.** Pure LQR runs on a larger lemniscate ($a = 1.4$) with a
  constant speed reference. The MPC and the cascade run on $a = 1.3$ with curvature-based speed
  profiles and stricter torque limits. The table compares the controllers *as they were
  tuned in each experiment*, not under a single common benchmark.
* **Pure LQR** gives the smallest lateral error, but it cannot handle constraints or a speed
  profile. Its speed settles at about 0.6 m/s instead of 0.5 m/s because of the mismatch in
  $\eta$ (section 2.4).
* **Pure MPC** handles constraints and the speed profile explicitly. Its error is the largest and
  follows a periodic pattern, one excursion per lobe.
* **The cascade** reduces the RMS error of the pure MPC by about 33 % and the per-step computation
  cost by an order of magnitude compared with a nonlinear solve. Its speed signal shows
  high-frequency content around the 0.2 m/s floor of the profile (bottom-right plot). That is the
  main point to improve next (see below).

**Conclusion.** The theoretical advantages of the MPC (anticipation and constraints) are real.
This implementation and test show, however, that calibration and implementation factors explain
a good part of the observed gap, whichever architecture is better in principle: the $\eta$ still to
be fixed in the LQR and the independent tuning of $Q, R$ in each controller. The practical
conclusion is not "the pure LQR is better". A performance comparison is only reliable when the
controllers are calibrated under a common criterion.

## Digital twin

The results above correspond to the ideal scenario: the controller knows the exact state and the
actuators respond instantly. Notebook
[05_ruido_y_robustez](../notebooks/05_ruido_y_robustez.ipynb) (Spanish) repeats the evaluation
with the digital twin (AS5600 encoder + gyroscope odometry, SG90 servo with 50 Hz PWM refresh,
motor noise and plant variation). With 40 s and five seeds per controller:

| Controller | Nominal RMS [cm] | Digital-twin RMS [cm] | Valid runs |
|---|---|---|---|
| Pure LQR | 0.17 | – | 0/5 |
| Pure MPC | 2.06 | 2.87 ± 0.52 | 5/5 |
| Cascade MPC + LQR | 1.29 | 8.9 ± 1.4 | 2/5 |

* The speed channel of the pure LQR becomes unstable with about 10 ms of delay in the speed
  measurement, which is what differentiating the encoder angle introduces.
* The cascade is sensitive to the servo refresh rate: below about 200 Hz the car weaves, and an
  analog SG90 runs at 50 Hz. Together with the odometry drift, the car leaves the track in several seeds.
* The pure MPC, which already runs at 20 Hz and penalises input variation, is the most robust.

**Tuning the LQR for the digital twin.** Separating the sources of error shows that the LQR fails
because of the estimator (with the exact state it completes every run) and that two effects are
involved: the speed loop saturates the torque (±0.08 N m) and the wheel carrying the encoder slips;
and the odometry accumulates position drift. With a maximum torque of 0.01 N m and a target speed of
0.45 m/s ([`configs/lqr_digital_twin_tuned.yaml`](../configs/lqr_digital_twin_tuned.yaml)) the torque
no longer saturates and the LQR completes 4 of 5 runs on the figure-eight (lap RMS 1.5 to 2.7 cm in
the valid ones) and 5 of 5 on the circle, with 60 s and seeds 0 to 4. In the ideal scenario the same
setting gives 0.30 cm on the figure-eight (0.18 cm with the original values). The runs that still
fail are due to odometry drift, which only an absolute position measurement can correct. Which seeds
fail depends on the computer: a difference in the last decimal (another numpy or scipy version,
another operating system) changes the accumulated noise, and a check with 10 seeds and 40 s gave
6 to 7 valid runs depending on the version. On the wavy
oval the setting is not enough (1 of 4 valid runs); none of the tested variants of torque, speed and
look-ahead solved it without degrading the figure-eight. The web platform uses this setting by
default for the LQR in the digital twin.

These results partly rely on estimated values; they point to what should be measured and addressed
before moving to the real vehicle: the servo refresh rate (or a redesign of the lateral loop that
accounts for that delay) and an absolute position correction.

## Possible next steps

* Recalibrate $\eta$ in the pure LQR (and check the value used by the pure MPC, section 1.2) to see
  whether its advantage holds with an internal model as faithful as the others.
* Compare the mean error over **all** laps, not only the worst one (`compare_controllers.py`
  already reports both).
* Repeat the test on a course with more aggressive curvature, where the MPC's anticipation
  should matter more.
* Benchmark all three controllers on the same course, speed profile and torque limits.
* Smooth the speed loop of the cascade further: a rate penalty $\Delta u$ in the speed MPC, or
  a filter on the measured speed.
* Fix the curvature regularisation (section 1.4) and re-tune.
* Hardware-in-the-loop on the real car (servo SG90, AS5600 encoder, IMU).
