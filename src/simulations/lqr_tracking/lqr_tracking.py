"""
Pure LQR path tracking on the figure-eight (MuJoCo).

A single 4-state MIMO LQR computes both the steering angle and the drive
torque from the error state [e_x, e_y, e_yaw, e_v] with respect to a
look-ahead point on the path. This example was developed to understand the
behaviour of LQR on its own before building the cascade.

Run:
    python src/simulations/lqr_tracking/lqr_tracking.py            # interactive viewer
    python src/simulations/lqr_tracking/lqr_tracking.py --headless --time 60
    python run.py configs/lqr.yaml                                  # same, from a config file
"""

import os
import sys

import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from src.components.controllers.lqr_mimo import LQRController  # noqa: E402
from src.components.course.tracks import build_track, check_track  # noqa: E402
from src.components.course.path_tools import build_arclength, lookahead_index  # noqa: E402
from src.components.simulation_runner import SimulationRunner, standard_arguments  # noqa: E402
from src.components.vehicle.mujoco_car import WHEELBASE, model_timestep  # noqa: E402

NAME, TITLE, TRACK_RGBA, TRACK_STRIDE = "LQR", "Pure LQR", (1.0, 0.4, 0.0, 0.6), 4

# --- default parameters (overridable from a YAML config) ------------------------
DEFAULT_TRACK = dict(shape="figure_eight", num_points=400, scale=1.4, reverse=True, mirror_y=False, start_at_max_x=False,
                     radius=0.8, semi_axis_x=1.4, semi_axis_y=0.9, waves=8, amplitude=0.05)  # circle / wavy_oval
DEFAULT_PARAMS = dict(
    dt_control=0.02,          # dt used to discretise the LQR model [s]
    eta=8.0,                  # torque -> acceleration gain used by the LQR model
    v_target=0.5,             # constant reference speed [m/s]
    max_torque=0.08,          # margin below the physical limit (+-0.098 N*m)
    max_steer_deg=20.0,       # steering saturation [deg]
    lookahead=0.05,           # look-ahead distance [m of arc]
    heading_lookahead=0.02,   # extra distance used to compute the path heading [m]
    steer_lpf=0.35,           # servo smoothing: delta = (1-a)*delta_prev + a*delta_new
    Q=[12.0, 35.0, 15.0, 1.0],  # weights on [e_x, e_y, e_yaw, e_v]
    R=[12.0, 9.0],              # weights on [delta, tau]
)


class LQRAgent:
    def __init__(self, path, dt_sim, params):
        self.p = params
        self.path = path
        self.s_acc, self.length = build_arclength(path)
        self.lqr = LQRController(L=WHEELBASE, dt=params["dt_control"], eta=params["eta"],
                                 Q=params["Q"], R=params["R"])
        self.max_steer = np.deg2rad(params["max_steer_deg"])
        self.reset()

    def reset(self):
        self.delta_prev = 0.0

    def step(self, obs):
        p, path = self.p, self.path
        x, y, yaw, v = obs["x"], obs["y"], obs["yaw"], obs["v"]

        i_tgt = lookahead_index(self.s_acc, self.length, obs["idx"], p["lookahead"])
        i_nxt = lookahead_index(self.s_acc, self.length, i_tgt, p["heading_lookahead"])
        yaw_ref = np.arctan2(path[i_nxt, 1] - path[i_tgt, 1], path[i_nxt, 0] - path[i_tgt, 0])
        e_yaw = np.arctan2(np.sin(yaw_ref - yaw), np.cos(yaw_ref - yaw))

        state = np.array([x, y, yaw, v])
        reference = np.array([path[i_tgt, 0], path[i_tgt, 1], yaw + e_yaw, p["v_target"]])
        u_steer, u_torque = self.lqr.solve(state, reference)

        delta = float(np.clip(u_steer, -self.max_steer, self.max_steer))
        delta = (1.0 - p["steer_lpf"]) * self.delta_prev + p["steer_lpf"] * delta
        self.delta_prev = delta
        torque = float(np.clip(u_torque, -p["max_torque"], p["max_torque"]))
        return delta, torque


def make_runner(params=None, track=None, uncertainty=None):
    """Build the simulation. ``params``/``track`` override the defaults above."""
    params = {**DEFAULT_PARAMS, **(params or {})}
    path = build_track(**{**DEFAULT_TRACK, **(track or {})})
    check_track(path)
    agent = LQRAgent(path, model_timestep(), params)
    return SimulationRunner(agent, path, name=NAME, title=TITLE, track_rgba=TRACK_RGBA,
                            track_stride=TRACK_STRIDE, uncertainty=uncertainty)


def main():
    args = standard_arguments(__doc__.splitlines()[1]).parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    make_runner().run(sim_time=args.time, headless=args.headless, gif=args.gif,
                      plot=not args.no_plot, verbose=not args.quiet,
                      figure_path=os.path.join(root, "results", "worst_lap_lqr.png"))


if __name__ == "__main__":
    main()
