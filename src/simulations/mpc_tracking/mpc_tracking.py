"""
Pure nonlinear MPC path tracking on the figure-eight (MuJoCo).

A CasADi/IPOPT MPC on the kinematic bicycle model computes steering and
acceleration over a 12-step horizon; acceleration is converted to motor
torque with ``tau = a / eta``. This example was developed to understand the
behaviour of MPC on its own before building the cascade.

Run:
    python src/simulations/mpc_tracking/mpc_tracking.py            # interactive viewer
    python src/simulations/mpc_tracking/mpc_tracking.py --headless --time 60
    python run.py configs/mpc.yaml                                  # same, from a config file
"""

import os
import sys

import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from src.components.controllers.mpc_nonlinear import MPCController  # noqa: E402
from src.components.course.tracks import build_track, check_track  # noqa: E402
from src.components.course.path_tools import build_arclength, lookahead_index, speed_profile  # noqa: E402
from src.components.filters import LowPassFilter, SlewRateLimiter  # noqa: E402
from src.components.simulation_runner import SimulationRunner, standard_arguments  # noqa: E402
from src.components.vehicle.mujoco_car import STEER_LIMIT, WHEELBASE, model_timestep  # noqa: E402

NAME, TITLE, TRACK_RGBA, TRACK_STRIDE = "MPC", "Pure MPC", (0.0, 0.6, 1.0, 0.7), 3

# --- default parameters (overridable from a YAML config) ------------------------
DEFAULT_TRACK = dict(shape="figure_eight", num_points=400, scale=1.3, reverse=False, mirror_y=True, start_at_max_x=False,
                     radius=0.8, semi_axis_x=1.4, semi_axis_y=0.9, waves=8, amplitude=0.05)  # circle / wavy_oval
DEFAULT_PARAMS = dict(
    eta=115.6,                # torque -> acceleration gain used by the MPC model
    u_min=-0.020,             # torque bounds [N*m] (more braking than traction authority)
    u_max=0.012,
    v_safety_limit=0.70,      # watchdog: full braking above this speed [m/s]
    decimation=25,            # MPC solved every 25 physics steps -> Ts = 50 ms
    horizon=12,
    v_floor_preview=0.30,     # minimum speed used to space the horizon along the path [m/s]
    v_max_profile=0.45,       # speed profile: v = clip(v_max / (1 + c*kappa), v_min, v_max)
    v_min_profile=0.15,
    curvature_factor=0.4,
    v_max_state=0.55,         # state bound on v inside the MPC [m/s]
    steer_lpf=0.35,           # post-filter of the steering command
    steer_slew_deg=3.0,       # max steering change per MPC solve [deg]
    torque_lpf=0.3,
    weights=dict(Q_pos=4.5, Q_yaw=2.0, Q_v=6.0, R_steer=1.0, R_accel=0.05,
                 R_dsteer=8.0, R_daccel=6.0),
)


def horizon_reference(s_acc, length, idx_start, path, v_profile, ts, v_act, N, v_floor):
    """[x, y, yaw, v] reference for the horizon, spaced by arc length.

    The spacing uses ``max(v_act, v_floor) * ts``: with ``v_act`` alone the horizon
    shrinks exactly when the car slows down for a tight curve, i.e. when
    anticipation is needed the most.
    """
    n = len(path)
    step = max(v_act, v_floor) * ts
    ref = np.zeros((N, 4))
    for i in range(N):
        idx = lookahead_index(s_acc, length, idx_start, i * step)
        nxt = (idx + 1) % n
        ref[i, 0:2] = path[idx]
        ref[i, 2] = np.arctan2(path[nxt, 1] - path[idx, 1], path[nxt, 0] - path[idx, 0])
        ref[i, 3] = v_profile[idx]
    return ref


class MPCAgent:
    def __init__(self, path, dt_sim, params):
        p = self.p = params
        self.path = path
        self.s_acc, self.length = build_arclength(path)
        self.v_profile, self.curvatures = speed_profile(path, p["v_max_profile"], p["v_min_profile"],
                                                        p["curvature_factor"])
        self.ts = dt_sim * p["decimation"]
        self.mpc = MPCController(horizon=p["horizon"], dt=self.ts, eta=p["eta"], u_min=p["u_min"],
                                 u_max=p["u_max"], v_max=p["v_max_state"], wheelbase=WHEELBASE,
                                 **p["weights"])
        self.steer_lpf = LowPassFilter(alpha=p["steer_lpf"])
        self.steer_slew = SlewRateLimiter(np.deg2rad(p["steer_slew_deg"]))
        self.torque_lpf = LowPassFilter(alpha=p["torque_lpf"])
        self.reset()

    def reset(self):
        self.mpc.reset()
        self.steer_slew.reset(0.0)
        self.steer_lpf.reset(0.0)
        self.torque_lpf.reset(0.0)
        self.delta = 0.0
        self.torque = 0.0

    def step(self, obs):
        p = self.p
        if obs["step"] % p["decimation"] == 0:      # zero-order hold between solves
            state = np.array([obs["x"], obs["y"], obs["yaw"], obs["v"]])
            ref = horizon_reference(self.s_acc, self.length, obs["idx"], self.path,
                                    self.v_profile, self.ts, obs["v"], self.mpc.N, p["v_floor_preview"])
            delta_raw, accel = self.mpc.compute_control(state, ref)

            torque = float(np.clip(accel / p["eta"], p["u_min"], p["u_max"]))
            torque = float(np.clip(self.torque_lpf.filter(torque), p["u_min"], p["u_max"]))
            if obs["v"] > p["v_safety_limit"]:      # model-independent safety net
                torque = p["u_min"]
                self.torque_lpf.reset(p["u_min"])
            self.torque = torque

            delta = self.steer_lpf.filter(self.steer_slew.limit(delta_raw))
            self.delta = float(np.clip(delta, -STEER_LIMIT, STEER_LIMIT))
        return self.delta, self.torque


def make_runner(params=None, track=None, uncertainty=None):
    """Build the simulation. ``params``/``track`` override the defaults above."""
    params = {**DEFAULT_PARAMS, **(params or {})}
    params["weights"] = {**DEFAULT_PARAMS["weights"], **params.get("weights", {})}
    path = build_track(**{**DEFAULT_TRACK, **(track or {})})
    check_track(path)
    agent = MPCAgent(path, model_timestep(), params)
    return SimulationRunner(agent, path, name=NAME, title=TITLE, track_rgba=TRACK_RGBA,
                            track_stride=TRACK_STRIDE, uncertainty=uncertainty)


def main():
    args = standard_arguments(__doc__.splitlines()[1]).parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    make_runner().run(sim_time=args.time, headless=args.headless, gif=args.gif,
                      plot=not args.no_plot, verbose=not args.quiet,
                      figure_path=os.path.join(root, "results", "worst_lap_mpc.png"))


if __name__ == "__main__":
    main()
