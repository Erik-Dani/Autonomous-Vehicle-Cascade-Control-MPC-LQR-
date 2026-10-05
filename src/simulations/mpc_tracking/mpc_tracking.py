"""
Pure nonlinear MPC path tracking on the figure-eight (MuJoCo).

A CasADi/IPOPT MPC on the kinematic bicycle model computes steering and
acceleration over a 12-step horizon; acceleration is converted to motor
torque with ``tau = a / eta``. This example was developed to understand the
behaviour of MPC on its own before building the cascade.

Run:
    python src/simulations/mpc_tracking/mpc_tracking.py            # interactive viewer
    python src/simulations/mpc_tracking/mpc_tracking.py --headless --time 60
"""

import os
import sys

import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from src.components.controllers.mpc_nonlinear import MPCController  # noqa: E402
from src.components.course.figure_eight import generate_figure_eight  # noqa: E402
from src.components.course.path_tools import build_arclength, lookahead_index, speed_profile  # noqa: E402
from src.components.filters import LowPassFilter, SlewRateLimiter  # noqa: E402
from src.components.simulation_runner import SimulationRunner, standard_arguments  # noqa: E402
from src.components.vehicle.mujoco_car import STEER_LIMIT, WHEELBASE  # noqa: E402

# --- parameters -----------------------------------------------------------------
ETA = 115.6                   # torque -> acceleration, calibrated against the XML
U_MIN, U_MAX = -0.020, 0.012  # torque bounds [N*m] (more braking than traction authority)
V_SAFETY_LIMIT = 0.70         # watchdog: full braking above this speed [m/s]
DECIMATION = 25               # MPC solved every 25 physics steps -> Ts = 50 ms
HORIZON = 12
V_FLOOR_PREVIEW = 0.30        # minimum speed used to space the horizon along the path
V_MAX_PROFILE, V_MIN_PROFILE, CURVATURE_FACTOR = 0.45, 0.15, 0.4


def build_path():
    path = generate_figure_eight(num_points=400, scale=1.3)
    path[:, 1] = -path[:, 1]          # clockwise, as in the original experiment
    return path


def horizon_reference(s_acc, length, idx_start, path, v_profile, ts, v_act, N):
    """[x, y, yaw, v] reference for the horizon, spaced by arc length.

    The spacing uses ``max(v_act, V_FLOOR_PREVIEW) * ts``: with ``v_act`` alone the
    horizon shrinks exactly when the car slows down for a tight curve, i.e. when
    anticipation is needed the most.
    """
    n = len(path)
    step = max(v_act, V_FLOOR_PREVIEW) * ts
    ref = np.zeros((N, 4))
    for i in range(N):
        idx = lookahead_index(s_acc, length, idx_start, i * step)
        nxt = (idx + 1) % n
        ref[i, 0:2] = path[idx]
        ref[i, 2] = np.arctan2(path[nxt, 1] - path[idx, 1], path[nxt, 0] - path[idx, 0])
        ref[i, 3] = v_profile[idx]
    return ref


class MPCAgent:
    def __init__(self, path, dt_sim):
        self.path = path
        self.s_acc, self.length = build_arclength(path)
        self.v_profile, self.curvatures = speed_profile(path, V_MAX_PROFILE, V_MIN_PROFILE, CURVATURE_FACTOR)
        self.ts = dt_sim * DECIMATION
        self.mpc = MPCController(horizon=HORIZON, dt=self.ts, eta=ETA, u_min=U_MIN, u_max=U_MAX,
                                 v_max=0.55, wheelbase=WHEELBASE)
        self.steer_lpf = LowPassFilter(alpha=0.35)
        self.steer_slew = SlewRateLimiter(np.deg2rad(3.0))
        self.torque_lpf = LowPassFilter(alpha=0.3)
        self.reset()

    def reset(self):
        self.mpc.reset()
        self.steer_slew.reset(0.0)
        self.steer_lpf.reset(0.0)
        self.torque_lpf.reset(0.0)
        self.delta = 0.0
        self.torque = 0.0

    def step(self, obs):
        if obs["step"] % DECIMATION == 0:      # zero-order hold between solves
            state = np.array([obs["x"], obs["y"], obs["yaw"], obs["v"]])
            ref = horizon_reference(self.s_acc, self.length, obs["idx"], self.path,
                                    self.v_profile, self.ts, obs["v"], self.mpc.N)
            delta_raw, accel = self.mpc.compute_control(state, ref)

            torque = float(np.clip(accel / ETA, U_MIN, U_MAX))
            torque = float(np.clip(self.torque_lpf.filter(torque), U_MIN, U_MAX))
            if obs["v"] > V_SAFETY_LIMIT:      # model-independent safety net
                torque = U_MIN
                self.torque_lpf.reset(U_MIN)
            self.torque = torque

            delta = self.steer_lpf.filter(self.steer_slew.limit(delta_raw))
            self.delta = float(np.clip(delta, -STEER_LIMIT, STEER_LIMIT))
        return self.delta, self.torque


def make_runner():
    path = build_path()
    import mujoco
    from src.components.vehicle.mujoco_car import MODEL_PATH
    dt = mujoco.MjModel.from_xml_path(MODEL_PATH).opt.timestep
    return SimulationRunner(MPCAgent(path, dt), path, name="MPC", title="Pure MPC",
                            track_rgba=(0.0, 0.6, 1.0, 0.7), track_stride=3)


def main():
    args = standard_arguments(__doc__.splitlines()[1]).parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    make_runner().run(sim_time=args.time, headless=args.headless, gif=args.gif,
                      plot=not args.no_plot, verbose=not args.quiet,
                      figure_path=os.path.join(root, "results", "worst_lap_mpc.png"))


if __name__ == "__main__":
    main()
