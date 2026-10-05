"""
Outer (longitudinal) loop of the cascade: linear MPC for speed, solved in
closed form.

Problem over a horizon of N steps:

    min_U  sum_{k=0}^{N-1}  q_v (v_{k+1} - v_ref_k)^2 + r_u u_k^2
    s.t.   v_{k+1} = v_k + eta * Ts * u_k,       u_min <= u_k <= u_max

Stacking the predictions ``V = Sx v_0 + Su U`` with ``Su`` lower-triangular
(entries ``b = eta * Ts``) and ``Sx = 1``, the unconstrained optimum is

    U* = -(Su^T Q Su + R)^{-1} Su^T Q (Sx v_0 - V_ref) = -M (Sx v_0 - V_ref)

``M`` is precomputed once, so each control update is a matrix-vector product
(> 100x faster than an iterative solver, which matters at 50-500 Hz). The
input bounds are enforced afterwards by clipping (exact while unsaturated).

Before solving, the reference profile is capped by the Coulomb traction limit
``v <= sqrt(mu_s * g / kappa)`` over the whole horizon, and the torque output
goes through a low-pass filter.
"""

import numpy as np

from src.components.filters import LowPassFilter


class SpeedMPC:
    def __init__(self, horizon_N=10, dt=0.002, eta=8.0,
                 q_v=10.0, r_u=0.1,
                 u_min=-0.015, u_max=0.050,
                 mu_s=0.8, g=9.81,
                 lpf_alpha=0.3):
        self.N = horizon_N
        self.dt = dt
        self.eta = eta
        self.q_v, self.r_u = q_v, r_u
        self.u_min, self.u_max = u_min, u_max
        self.mu_s, self.g = mu_s, g

        b = eta * dt
        self.Su = np.tril(np.ones((self.N, self.N))) * b
        self.Sx = np.ones((self.N, 1))
        Q = q_v * np.eye(self.N)
        R = r_u * np.eye(self.N)
        self.M = np.linalg.inv(self.Su.T @ Q @ self.Su + R) @ self.Su.T @ Q

        self.torque_lpf = LowPassFilter(alpha=lpf_alpha)

    def traction_limit(self, v_profile, curvatures):
        """Cap the profile with ``sqrt(mu_s g / kappa)`` wherever ``kappa > 0.01``."""
        v = np.array(v_profile, dtype=float)
        k = np.array(curvatures, dtype=float)
        mask = k > 0.01
        v_max = np.sqrt((self.mu_s * self.g) / np.maximum(k, 1e-6))
        v[mask] = np.minimum(v[mask], v_max[mask])
        return v

    def optimal_sequence(self, v0, v_ref):
        """Unconstrained optimal input sequence U* (length N) for a reference of length N."""
        ref = np.asarray(v_ref, dtype=float).reshape(-1, 1)
        return (-self.M @ (self.Sx * v0 - ref)).flatten()

    def compute_torque(self, v_act, v_profile, max_torque=0.050, curvatures=None):
        """Return the filtered drive torque for the current step."""
        ref = np.asarray(v_profile[:self.N], dtype=float)
        if curvatures is not None:
            ref = self.traction_limit(ref, curvatures[:self.N])
        if ref.shape[0] < self.N:
            pad = np.full(self.N - ref.shape[0], ref[-1] if ref.size else v_act)
            ref = np.concatenate([ref, pad])

        u_hi = min(self.u_max, max_torque)
        U = np.clip(self.optimal_sequence(v_act, ref), self.u_min, u_hi)
        torque = self.torque_lpf.filter(float(U[0]))
        return float(np.clip(torque, self.u_min, u_hi))

    def reset(self, u0=0.0):
        self.torque_lpf.reset(u0)
