"""
Pure MPC: nonlinear model predictive controller (steering + acceleration)
built with CasADi and solved with IPOPT.

Prediction model: kinematic bicycle (``vehicle/kinematic_model.py``),
Euler-discretised with step ``dt`` over a horizon of ``N`` steps.

Cost (k = 0 .. N-1):

    J = sum  Q_pos [(x_k - x_ref)^2 + (y_k - y_ref)^2] + Q_yaw wrap(yaw_k - yaw_ref)^2
           + Q_v (v_k - v_ref)^2 + R_steer delta_k^2 + R_accel a_k^2
           + R_dsteer (delta_k - delta_{k-1})^2 + R_daccel (a_k - a_{k-1})^2

where for k = 0 the "previous" input is the control actually applied last time.
The rate (move-suppression) terms remove the bang-bang chattering seen without
them. Acceleration bounds derive from the real motor torque: a = eta * tau.

The solution is warm-started with the previous optimum *shifted one step*
(standard receding-horizon practice), which keeps IPOPT near the same local
optimum between calls.
"""

import casadi as ca
import numpy as np

from src.components.vehicle.kinematic_model import bicycle_model


class MPCController:
    def __init__(self, horizon=15, dt=0.05, eta=8.0, u_min=-0.04, u_max=0.050,
                 v_max=0.45, wheelbase=0.07,
                 Q_pos=4.5, Q_yaw=2.0, Q_v=6.0,
                 R_steer=1.0, R_accel=0.05, R_dsteer=8.0, R_daccel=6.0,
                 steer_limit=0.52):
        self.N = horizon
        self.dt = dt
        self.eta = eta
        self.a_min = eta * u_min
        self.a_max = eta * u_max

        f_model, n_states, n_controls = bicycle_model(wheelbase=wheelbase)
        self.n_states, self.n_controls = n_states, n_controls

        X = ca.SX.sym("X", n_states, self.N + 1)
        U = ca.SX.sym("U", n_controls, self.N)
        # parameters: x0 (4) + u_prev (2) + reference [x, y, yaw, v] * N
        P = ca.SX.sym("P", n_states + n_controls + self.N * 4)

        cost = 0
        g = [X[:, 0] - P[0:4]]
        u_prev = P[4:6]

        for k in range(self.N):
            st, con = X[:, k], U[:, k]
            base = 6 + 4 * k
            ref_x, ref_y, ref_yaw, ref_v = P[base], P[base + 1], P[base + 2], P[base + 3]

            dyaw = st[2] - ref_yaw
            e_yaw = ca.atan2(ca.sin(dyaw), ca.cos(dyaw))

            cost += Q_pos * (st[0] - ref_x) ** 2 + Q_pos * (st[1] - ref_y) ** 2
            cost += Q_yaw * e_yaw ** 2
            cost += Q_v * (st[3] - ref_v) ** 2
            cost += R_steer * con[0] ** 2 + R_accel * con[1] ** 2

            d_con = con - (u_prev if k == 0 else U[:, k - 1])
            cost += R_dsteer * d_con[0] ** 2 + R_daccel * d_con[1] ** 2

            g.append(X[:, k + 1] - (st + self.dt * f_model(st, con)))

        nlp = {
            "f": cost,
            "x": ca.vertcat(ca.reshape(X, -1, 1), ca.reshape(U, -1, 1)),
            "g": ca.vertcat(*g),
            "p": P,
        }
        opts = {"ipopt.print_level": 0, "ipopt.sb": "yes", "print_time": 0,
                "ipopt.acceptable_tol": 1e-6, "ipopt.max_iter": 150}
        self.solver = ca.nlpsol("solver", "ipopt", nlp, opts)

        self.lbg = [0] * (n_states * (self.N + 1))
        self.ubg = [0] * (n_states * (self.N + 1))
        self.lbx, self.ubx = [], []
        for _ in range(self.N + 1):                       # states: only v is bounded
            self.lbx.extend([-ca.inf, -ca.inf, -ca.inf, 0.0])
            self.ubx.extend([ca.inf, ca.inf, ca.inf, v_max])
        for _ in range(self.N):                           # inputs: servo and motor limits
            self.lbx.extend([-steer_limit, self.a_min])
            self.ubx.extend([steer_limit, self.a_max])

        self._n_states_block = n_states * (self.N + 1)
        self._n_opt_vars = self._n_states_block + n_controls * self.N
        self.reset()

    def compute_control(self, current_state, reference_path):
        """``reference_path``: (N, 4) array [x, y, yaw, v]. Returns ``(delta, accel)``."""
        p = np.concatenate([current_state, self._u_prev_applied, reference_path[:, 0:4].flatten()])
        sol = self.solver(x0=self._prev_sol, lbx=self.lbx, ubx=self.ubx,
                          lbg=self.lbg, ubg=self.ubg, p=p)
        sol_x = np.array(sol["x"]).flatten()

        x_mat = sol_x[:self._n_states_block].reshape((self.n_states, self.N + 1), order="F")
        u_sol = sol_x[self._n_states_block:].reshape((self.n_controls, self.N), order="F")

        # shifted warm start for the next call
        x_shift = np.hstack([x_mat[:, 1:], x_mat[:, -1:]])
        u_shift = np.hstack([u_sol[:, 1:], u_sol[:, -1:]])
        self._prev_sol = np.concatenate([x_shift.flatten(order="F"), u_shift.flatten(order="F")])

        delta, accel = float(u_sol[0, 0]), float(u_sol[1, 0])
        self._u_prev_applied = np.array([delta, accel])
        self.last_prediction = x_mat          # handy for plotting the predicted horizon
        return delta, accel

    def reset(self):
        """Clear warm start and rate-penalty memory (call after repositioning the car)."""
        self._prev_sol = np.zeros(self._n_opt_vars)
        self._u_prev_applied = np.zeros(self.n_controls)
        self.last_prediction = None
