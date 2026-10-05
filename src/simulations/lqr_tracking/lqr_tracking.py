"""
Pure LQR path tracking on the figure-eight (MuJoCo).

A single 4-state MIMO LQR computes both the steering angle and the drive
torque from the error state [e_x, e_y, e_yaw, e_v] with respect to a
look-ahead point on the path. This example was developed to understand the
behaviour of LQR on its own before building the cascade.

Run:
    python src/simulations/lqr_tracking/lqr_tracking.py            # interactive viewer
    python src/simulations/lqr_tracking/lqr_tracking.py --headless --time 60
"""

import os
import sys

import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from src.components.controllers.lqr_mimo import LQRController  # noqa: E402
from src.components.course.figure_eight import generate_figure_eight  # noqa: E402
from src.components.course.path_tools import build_arclength, lookahead_index  # noqa: E402
from src.components.simulation_runner import SimulationRunner, standard_arguments  # noqa: E402
from src.components.vehicle.mujoco_car import WHEELBASE  # noqa: E402

# --- parameters -----------------------------------------------------------------
DT_CONTROL = 0.02             # dt used to discretise the LQR model
ETA = 8.0                     # torque -> acceleration gain used by the LQR model
V_TARGET = 0.5                # constant reference speed [m/s]
MAX_TORQUE = 0.08             # margin below the physical limit (+-0.098 N*m)
MAX_STEER = np.deg2rad(20.0)
LOOKAHEAD = 0.05              # look-ahead distance [m of arc]
HEADING_LOOKAHEAD = 0.02      # extra distance used to compute the path heading [m]
STEER_LPF = 0.35              # servo smoothing: delta = 0.65*delta_prev + 0.35*delta_new


def build_path():
    return generate_figure_eight(num_points=400, scale=1.4)[::-1].copy()


class LQRAgent:
    def __init__(self, path):
        self.path = path
        self.s_acc, self.length = build_arclength(path)
        self.lqr = LQRController(L=WHEELBASE, dt=DT_CONTROL, eta=ETA)
        self.reset()

    def reset(self):
        self.delta_prev = 0.0

    def step(self, obs):
        path = self.path
        x, y, yaw, v = obs["x"], obs["y"], obs["yaw"], obs["v"]

        i_tgt = lookahead_index(self.s_acc, self.length, obs["idx"], LOOKAHEAD)
        i_nxt = lookahead_index(self.s_acc, self.length, i_tgt, HEADING_LOOKAHEAD)
        yaw_ref = np.arctan2(path[i_nxt, 1] - path[i_tgt, 1], path[i_nxt, 0] - path[i_tgt, 0])
        e_yaw = np.arctan2(np.sin(yaw_ref - yaw), np.cos(yaw_ref - yaw))

        state = np.array([x, y, yaw, v])
        reference = np.array([path[i_tgt, 0], path[i_tgt, 1], yaw + e_yaw, V_TARGET])
        u_steer, u_torque = self.lqr.solve(state, reference)

        delta = float(np.clip(u_steer, -MAX_STEER, MAX_STEER))
        delta = (1.0 - STEER_LPF) * self.delta_prev + STEER_LPF * delta
        self.delta_prev = delta
        torque = float(np.clip(u_torque, -MAX_TORQUE, MAX_TORQUE))
        return delta, torque


def make_runner():
    path = build_path()
    return SimulationRunner(LQRAgent(path), path, name="LQR", title="Pure LQR",
                            track_rgba=(1.0, 0.4, 0.0, 0.6))


def main():
    args = standard_arguments(__doc__.splitlines()[1]).parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    make_runner().run(sim_time=args.time, headless=args.headless, gif=args.gif,
                      plot=not args.no_plot, verbose=not args.quiet,
                      figure_path=os.path.join(root, "results", "worst_lap_lqr.png"))


if __name__ == "__main__":
    main()
