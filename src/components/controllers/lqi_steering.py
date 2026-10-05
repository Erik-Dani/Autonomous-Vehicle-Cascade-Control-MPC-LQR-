"""
Inner (lateral) loop of the cascade: LQI steering controller with gain
scheduling, curvature feed-forward and curvature-scheduled smoothing.

Augmented error state ``X = [e_lat, e_yaw, integral(e_lat)]``; discrete model
linearised about speed ``v`` (rear-axle kinematic bicycle):

    A = [[1,  dt*v, 0],        B = [[0       ],
         [0,  1,    0],             [dt*v/L  ],
         [dt, 0,    1]]             [0       ]]

Design choices
--------------
* **Gain scheduling** - the DARE is solved *offline* on a speed grid
  ``v in [v_min, v_max]``; online the gain is only interpolated with the
  (low-pass filtered) measured speed. Solving the DARE every 2 ms with a noisy
  speed made K jump between steps and those jumps reached the wheels.
* **Integral action (LQI)** - removes the steady-state lateral error caused by
  persistent model mismatch (tyre slip, wheelbase error, ...). Anti-windup by
  clamping; the integral decays when the path curvature changes sign (the
  figure-eight inflection) so the bias of one curve is not carried into the
  next one, which turns the other way.
* **Feed-forward** - ``delta_ff = atan(L * kappa)``.
* **Smoothing** - slew-rate limiter followed by a low-pass filter. Their
  parameters are interpolated between a "straight" (smooth) and a
  "tight curve" (fast) setting according to ``|kappa|``, so the filter lag is
  not paid where steering is most urgent (a known source of corner cutting).
"""

import numpy as np
import scipy.linalg

from src.components.filters import LowPassFilter, SlewRateLimiter


class LQISteeringController:
    def __init__(self, L=0.07, dt=0.002,
                 v_min=0.05, v_max=0.6, v_step=0.01,
                 steer_limit=0.52,
                 max_slew_deg_per_step=3.0,
                 lpf_alpha=0.35,
                 v_filter_alpha=0.25,
                 Qi=40.0,
                 integral_clamp=0.15,
                 max_slew_deg_per_step_curve=9.0,
                 lpf_alpha_curve=0.70,
                 curvature_ref_filters=3.0,
                 decay_integral_on_curvature_sign_change=True,
                 integral_decay_factor=0.25,
                 min_curvature_for_sign=0.05,
                 Q_lat=200.0, Q_yaw=20.0, R=1.0):
        self.L = L
        self.dt = dt
        self.Q = np.diag([Q_lat, Q_yaw, Qi])
        self.R = np.array([[R]])
        self.steer_limit = steer_limit
        self.integral_clamp = integral_clamp

        self.max_slew_straight = np.deg2rad(max_slew_deg_per_step)
        self.max_slew_curve = np.deg2rad(max_slew_deg_per_step_curve)
        self.lpf_alpha_straight = lpf_alpha
        self.lpf_alpha_curve = lpf_alpha_curve
        self.curvature_ref_filters = curvature_ref_filters

        self.decay_integral_on_sign_change = decay_integral_on_curvature_sign_change
        self.integral_decay_factor = integral_decay_factor
        self.min_curvature_for_sign = min_curvature_for_sign

        # --- offline gain table K(v) ---
        self.v_grid = np.arange(v_min, v_max + v_step, v_step)
        self.K_table = np.zeros((len(self.v_grid), 3))
        for i, v in enumerate(self.v_grid):
            A, B = self.model(v)
            P = scipy.linalg.solve_discrete_are(A, B, self.Q, self.R)
            K = np.linalg.inv(self.R + B.T @ P @ B) @ (B.T @ P @ A)
            self.K_table[i] = K[0]

        self.v_filter = LowPassFilter(alpha=v_filter_alpha)
        self.steer_lpf = LowPassFilter(alpha=self.lpf_alpha_straight)
        self.steer_slew = SlewRateLimiter(self.max_slew_straight)
        self.integral_e_lat = 0.0
        self._prev_curvature_sign = 0

    # ------------------------------------------------------------------
    def model(self, v):
        """Augmented discrete model (A, B) at speed ``v``."""
        dt, L = self.dt, self.L
        A = np.array([
            [1.0, dt * v, 0.0],
            [0.0, 1.0,    0.0],
            [dt,  0.0,    1.0],
        ])
        B = np.array([[0.0], [dt * (v / L)], [0.0]])
        return A, B

    def gain(self, v):
        """Interpolated gain K(v) from the offline table."""
        v_c = np.clip(v, self.v_grid[0], self.v_grid[-1])
        return np.array([np.interp(v_c, self.v_grid, self.K_table[:, j]) for j in range(3)])

    # ------------------------------------------------------------------
    def compute_steering(self, x, y, yaw, v, pt_target, pt_next, curvature):
        """Return ``(delta_cmd, e_lat)``.

        ``pt_target`` is the look-ahead point and ``pt_next`` a point further
        ahead used to obtain the path heading.
        """
        v_f = self.v_filter.filter(max(v, 0.05))
        K = self.gain(v_f)

        yaw_path = np.arctan2(pt_next[1] - pt_target[1], pt_next[0] - pt_target[0])
        dx, dy = pt_target[0] - x, pt_target[1] - y
        e_lat = -np.sin(yaw) * dx + np.cos(yaw) * dy
        e_yaw = np.arctan2(np.sin(yaw_path - yaw), np.cos(yaw_path - yaw))

        # integral decay at curvature inflection points
        if self.decay_integral_on_sign_change and abs(curvature) > self.min_curvature_for_sign:
            sign = 1 if curvature > 0 else -1
            if self._prev_curvature_sign != 0 and sign != self._prev_curvature_sign:
                self.integral_e_lat *= self.integral_decay_factor
            self._prev_curvature_sign = sign

        # integrator with anti-windup (clamping)
        self.integral_e_lat += e_lat * self.dt
        self.integral_e_lat = float(np.clip(self.integral_e_lat, -self.integral_clamp, self.integral_clamp))

        u_lqr = float(np.dot(K, np.array([e_lat, e_yaw, self.integral_e_lat])))
        delta_ff = np.arctan(self.L * curvature)
        delta_raw = float(np.clip(u_lqr + delta_ff, -self.steer_limit, self.steer_limit))

        # curvature-scheduled smoothing: w = 0 on straights, 1 on tight curves
        w = float(np.clip(abs(curvature) / self.curvature_ref_filters, 0.0, 1.0))
        max_slew = (1.0 - w) * self.max_slew_straight + w * self.max_slew_curve
        alpha = (1.0 - w) * self.lpf_alpha_straight + w * self.lpf_alpha_curve

        delta = self.steer_slew.limit(delta_raw, max_delta=max_slew)
        delta = self.steer_lpf.filter(delta, alpha=alpha)
        delta = float(np.clip(delta, -self.steer_limit, self.steer_limit))
        return delta, e_lat

    def reset(self, delta0=0.0):
        self.steer_slew.reset(delta0)
        self.steer_lpf.reset(delta0)
        self.v_filter.reset(None)
        self.integral_e_lat = 0.0
        self._prev_curvature_sign = 0
