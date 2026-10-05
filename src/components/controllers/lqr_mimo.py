"""
Pure LQR: 4-state MIMO tracking controller (steering + drive torque).

Error state (actual - reference, expressed in the vehicle frame)
    x = [e_x, e_y, e_yaw, e_v]
Inputs
    u = [delta, tau]

Continuous linearisation about a reference speed v_ref:

    A_c = [[0, 0, 0,     1],        B_c = [[0,         0  ],
           [0, 0, v_ref, 0],               [0,         0  ],
           [0, 0, 0,     0],               [v_ref / L, 0  ],
           [0, 0, 0,     0]]               [0,         eta]]

discretised with forward Euler (A_d = I + A_c dt, B_d = B_c dt). The gain
``K`` comes from the discrete algebraic Riccati equation and is cached while
``v_ref`` does not change by more than ``v_ref_cache_tol``.

``eta`` is the "virtual motor inertia" mapping torque [N*m] to longitudinal
acceleration [m/s^2] (a = eta * tau).

Sign convention: the regulator state is ``x = actual - reference`` and the
optimal law is ``u = -K x``. ``solve`` builds ``error_local = reference - actual
= -x``, therefore ``u = +K @ error_local`` (no extra minus sign).
"""

import numpy as np
import scipy.linalg as la


class LQRController:
    def __init__(self, L=0.07, dt=0.03, eta=8.0, v_ref_cache_tol=0.01,
                 Q=(12.0, 35.0, 15.0, 1.0), R=(12.0, 9.0)):
        self.L = L
        self.dt = dt
        self.eta = eta
        self.v_ref_cache_tol = v_ref_cache_tol
        self.Q = np.diag(Q)   # [e_x, e_y, e_yaw, e_v]
        self.R = np.diag(R)   # [delta, tau]
        self._K_cache = None
        self._v_ref_cache = None

    # ------------------------------------------------------------------
    def model(self, v_ref):
        """Discrete-time (A_d, B_d) linearised about ``v_ref``."""
        A_c = np.array([
            [0.0, 0.0, 0.0,   1.0],
            [0.0, 0.0, v_ref, 0.0],
            [0.0, 0.0, 0.0,   0.0],
            [0.0, 0.0, 0.0,   0.0],
        ])
        B_c = np.array([
            [0.0,            0.0],
            [0.0,            0.0],
            [v_ref / self.L, 0.0],
            [0.0,            self.eta],
        ])
        return np.eye(4) + A_c * self.dt, B_c * self.dt

    def discrete_lqr(self, A, B):
        P = la.solve_discrete_are(A, B, self.Q, self.R)
        return la.solve(self.R + B.T @ P @ B, B.T @ P @ A)

    def gain(self, v_ref):
        """LQR gain for ``v_ref`` (re-solves the DARE only if v_ref changed enough)."""
        if (self._K_cache is not None and self._v_ref_cache is not None
                and abs(v_ref - self._v_ref_cache) < self.v_ref_cache_tol):
            return self._K_cache
        A_d, B_d = self.model(v_ref)
        try:
            K = self.discrete_lqr(A_d, B_d)
        except la.LinAlgError:
            print("[LQRController] Warning: DARE did not converge, using fallback gain.")
            K = np.zeros((2, 4))
            K[0, 2] = 0.1
            K[1, 3] = 0.5
        self._K_cache, self._v_ref_cache = K, v_ref
        return K

    # ------------------------------------------------------------------
    def solve(self, x_actual, x_reference):
        """``x_actual``, ``x_reference``: [x, y, yaw, v] in world frame. Returns [delta, tau]."""
        yaw = x_actual[2]
        v_ref = max(0.1, x_reference[3])
        K = self.gain(v_ref)

        dx = x_reference[0] - x_actual[0]
        dy = x_reference[1] - x_actual[1]
        e_x = dx * np.cos(yaw) + dy * np.sin(yaw)
        e_y = -dx * np.sin(yaw) + dy * np.cos(yaw)
        e_yaw = x_reference[2] - x_actual[2]
        e_yaw = np.arctan2(np.sin(e_yaw), np.cos(e_yaw))
        e_v = x_reference[3] - x_actual[3]

        u = K @ np.array([e_x, e_y, e_yaw, e_v])
        return u.flatten()
