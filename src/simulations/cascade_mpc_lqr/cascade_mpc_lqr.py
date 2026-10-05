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
"""

import os
import sys

import numpy as np

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from src.components.controllers.lqi_steering import LQISteeringController  # noqa: E402
from src.components.controllers.mpc_speed import SpeedMPC  # noqa: E402
from src.components.course.figure_eight import generate_figure_eight  # noqa: E402
from src.components.course.path_tools import build_arclength, lookahead_index, speed_profile  # noqa: E402
from src.components.simulation_runner import SimulationRunner, standard_arguments  # noqa: E402
from src.components.vehicle.mujoco_car import WHEELBASE  # noqa: E402

# --- parameters -----------------------------------------------------------------
ETA = 260.8                   # torque -> acceleration, calibrated in 0.05-0.6 m/s
DECIMATION = 10               # speed MPC every 10 physics steps -> Ts = 20 ms
HORIZON = 10
MAX_TORQUE = 0.050
V_MAX_PROFILE, V_MIN_PROFILE = 0.38, 0.20

LOOKAHEAD_STRAIGHT = 0.05     # look-ahead on low curvature [m of arc]
LOOKAHEAD_CURVE = 0.025       # look-ahead on tight curves  [m of arc]
CURVATURE_REF_LOOKAHEAD = 3.0  # |kappa| at which the minimum look-ahead is used
HEADING_LOOKAHEAD_FACTOR = 2.0


def adaptive_lookahead(curvature):
    """Linear interpolation between the straight and tight-curve look-ahead."""
    w = float(np.clip(abs(curvature) / CURVATURE_REF_LOOKAHEAD, 0.0, 1.0))
    return (1.0 - w) * LOOKAHEAD_STRAIGHT + w * LOOKAHEAD_CURVE


def build_path():
    path = generate_figure_eight(num_points=900, scale=1.3)[::-1]
    return np.roll(path, -int(np.argmax(path[:, 0])), axis=0)


class CascadeAgent:
    def __init__(self, path, dt_sim):
        self.path = path
        self.s_acc, self.length = build_arclength(path)
        self.v_profile, self.curvatures = speed_profile(path, V_MAX_PROFILE, V_MIN_PROFILE, 0.9)
        self.ts = dt_sim * DECIMATION
        self.lqr = LQISteeringController(L=WHEELBASE, dt=dt_sim, max_slew_deg_per_step=3.0,
                                         lpf_alpha=0.35, Qi=40.0)
        self.mpc = SpeedMPC(horizon_N=HORIZON, dt=self.ts, eta=ETA, u_min=-0.015, u_max=0.050,
                            mu_s=0.8, g=9.81, lpf_alpha=0.3)
        self.reset()

    def reset(self):
        self.lqr.reset(0.0)
        self.mpc.reset(0.0)
        self.torque = 0.0

    def step(self, obs):
        s_acc, length = self.s_acc, self.length
        kappa = self.curvatures[obs["idx"]]

        la = adaptive_lookahead(kappa)
        i_tgt = lookahead_index(s_acc, length, obs["idx"], la)
        i_nxt = lookahead_index(s_acc, length, obs["idx"], la + HEADING_LOOKAHEAD_FACTOR * la)

        # inner loop: steering, every physics step
        delta, _ = self.lqr.compute_steering(obs["x"], obs["y"], obs["yaw"], obs["v"],
                                             self.path[i_tgt], self.path[i_nxt], kappa)

        # outer loop: speed MPC, decimated (zero-order hold in between)
        if obs["step"] % DECIMATION == 0:
            step = max(obs["v"], 0.05) * self.ts       # horizon spacing = v * Ts
            idx_h = [lookahead_index(s_acc, length, i_tgt, i * step) for i in range(self.mpc.N)]
            self.torque = self.mpc.compute_torque(obs["v"], self.v_profile[idx_h], max_torque=MAX_TORQUE,
                                                  curvatures=self.curvatures[idx_h])
        return delta, self.torque


def make_runner():
    path = build_path()
    import mujoco
    from src.components.vehicle.mujoco_car import MODEL_PATH
    dt = mujoco.MjModel.from_xml_path(MODEL_PATH).opt.timestep
    return SimulationRunner(CascadeAgent(path, dt), path, name="MPC+LQR", title="Cascade MPC + LQR",
                            track_rgba=(0.2, 0.8, 0.2, 0.6))


def main():
    args = standard_arguments(__doc__.splitlines()[1]).parse_args()
    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    make_runner().run(sim_time=args.time, headless=args.headless, gif=args.gif,
                      plot=not args.no_plot, verbose=not args.quiet,
                      figure_path=os.path.join(root, "results", "worst_lap_mpc_lqr.png"))


if __name__ == "__main__":
    main()
