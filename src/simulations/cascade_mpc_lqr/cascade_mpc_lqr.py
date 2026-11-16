"""
Cascade control MPC (speed) + LQR (steering) on the figure-eight (MuJoCo).

* Outer loop - linear speed MPC solved in closed form, every 10 physics
  steps (Ts = 20 ms), with a traction-limited, curvature-based speed profile.
* Inner loop - LQI steering controller with gain scheduling, curvature
  feed-forward and curvature-scheduled smoothing, every physics step (2 ms).
* Curvature-adaptive look-ahead measured in metres of arc.

Run:
    python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py            # interactive viewer
    python src/simulations/cascade_mpc_lqr/cascade_mpc_lqr.py --headless --time 60
    python run.py configs/cascade.yaml                                    # same, from a config file
"""

import os
import sys

import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from src.components.controllers.lqi_steering import LQISteeringController  # noqa: E402
from src.components.controllers.mpc_speed import SpeedMPC  # noqa: E402
from src.components.course.tracks import build_track, check_track  # noqa: E402
from src.components.course.path_tools import build_arclength, lookahead_index, speed_profile  # noqa: E402
from src.components.simulation_runner import SimulationRunner, standard_arguments  # noqa: E402
from src.components.vehicle.mujoco_car import WHEELBASE, model_timestep  # noqa: E402

NAME, TITLE, TRACK_RGBA, TRACK_STRIDE = "MPC+LQR", "Cascade MPC + LQR", (0.2, 0.8, 0.2, 0.6), 4

# --- default parameters (overridable from a YAML config) ------------------------
DEFAULT_TRACK = dict(shape="figure_eight", num_points=900, scale=1.3, reverse=True, mirror_y=False, start_at_max_x=True,
                     radius=0.8, semi_axis_x=1.4, semi_axis_y=0.9, waves=8, amplitude=0.05)  # circle / wavy_oval
DEFAULT_PARAMS = dict(
    # outer loop: speed MPC
    eta=260.8,                # torque -> acceleration, calibrated in 0.05-0.6 m/s
    decimation=10,            # speed MPC every 10 physics steps -> Ts = 20 ms
    horizon=10,
    q_v=10.0, r_u=0.1,        # MPC weights (speed error, torque)
    u_min=-0.015, u_max=0.050,  # torque bounds [N*m]
    max_torque=0.050,
    mu_s=0.8,                 # tyre-floor friction for the traction limit
    torque_lpf=0.3,
    v_max_profile=0.38, v_min_profile=0.20, curvature_factor=0.9,
    # inner loop: LQI steering
    Q_lat=200.0, Q_yaw=20.0, Qi=40.0, R=1.0,
    max_slew_deg=3.0, lpf_alpha=0.35,             # smoothing on low curvature
    max_slew_deg_curve=9.0, lpf_alpha_curve=0.70,  # smoothing on tight curves
    # curvature-adaptive look-ahead [m of arc]
    lookahead_straight=0.05, lookahead_curve=0.025,
    curvature_ref_lookahead=3.0,   # |kappa| at which the minimum look-ahead is used
    heading_lookahead_factor=2.0,
)


class CascadeAgent:
    def __init__(self, path, dt_sim, params):
        p = self.p = params
        self.path = path
        self.s_acc, self.length = build_arclength(path)
        self.v_profile, self.curvatures = speed_profile(path, p["v_max_profile"], p["v_min_profile"],
                                                        p["curvature_factor"])
        self.ts = dt_sim * p["decimation"]
        self.lqr = LQISteeringController(L=WHEELBASE, dt=dt_sim, max_slew_deg_per_step=p["max_slew_deg"],
                                         lpf_alpha=p["lpf_alpha"], Qi=p["Qi"],
                                         max_slew_deg_per_step_curve=p["max_slew_deg_curve"],
                                         lpf_alpha_curve=p["lpf_alpha_curve"],
                                         Q_lat=p["Q_lat"], Q_yaw=p["Q_yaw"], R=p["R"])
        self.mpc = SpeedMPC(horizon_N=p["horizon"], dt=self.ts, eta=p["eta"], q_v=p["q_v"], r_u=p["r_u"],
                            u_min=p["u_min"], u_max=p["u_max"], mu_s=p["mu_s"], g=9.81,
                            lpf_alpha=p["torque_lpf"])
        self.reset()

    def adaptive_lookahead(self, curvature):
        """Linear interpolation between the straight and tight-curve look-ahead."""
        p = self.p
        w = float(np.clip(abs(curvature) / p["curvature_ref_lookahead"], 0.0, 1.0))
        return (1.0 - w) * p["lookahead_straight"] + w * p["lookahead_curve"]

    def reset(self):
        self.lqr.reset(0.0)
        self.mpc.reset(0.0)
        self.torque = 0.0

    def step(self, obs):
        p, s_acc, length = self.p, self.s_acc, self.length
        kappa = self.curvatures[obs["idx"]]

        la = self.adaptive_lookahead(kappa)
        i_tgt = lookahead_index(s_acc, length, obs["idx"], la)
        i_nxt = lookahead_index(s_acc, length, obs["idx"], la + p["heading_lookahead_factor"] * la)

        # inner loop: steering, every physics step
        delta, _ = self.lqr.compute_steering(obs["x"], obs["y"], obs["yaw"], obs["v"],
                                             self.path[i_tgt], self.path[i_nxt], kappa)

        # outer loop: speed MPC, decimated (zero-order hold in between)
        if obs["step"] % p["decimation"] == 0:
            step = max(obs["v"], 0.05) * self.ts       # horizon spacing = v * Ts
            idx_h = [lookahead_index(s_acc, length, i_tgt, i * step) for i in range(self.mpc.N)]
            self.torque = self.mpc.compute_torque(obs["v"], self.v_profile[idx_h], max_torque=p["max_torque"],
                                                  curvatures=self.curvatures[idx_h])
        return delta, self.torque


def make_runner(params=None, track=None, uncertainty=None):
    """Build the simulation. ``params``/``track`` override the defaults above."""
    params = {**DEFAULT_PARAMS, **(params or {})}
    path = build_track(**{**DEFAULT_TRACK, **(track or {})})
    check_track(path)
    agent = CascadeAgent(path, model_timestep(), params)
    return SimulationRunner(agent, path, name=NAME, title=TITLE, track_rgba=TRACK_RGBA,
                            track_stride=TRACK_STRIDE, uncertainty=uncertainty)


def main():
    args = standard_arguments(__doc__.splitlines()[1]).parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    make_runner().run(sim_time=args.time, headless=args.headless, gif=args.gif,
                      plot=not args.no_plot, verbose=not args.quiet,
                      figure_path=os.path.join(root, "results", "worst_lap_mpc_lqr.png"))


if __name__ == "__main__":
    main()
