"""
Common simulation loop for the three examples.

An *agent* (the controller wrapper defined in each simulation script) must
implement::

    agent.reset()
    delta, torque = agent.step(obs)

where ``obs`` is a dict with the rear-axle pose ``x, y, yaw, v``, the nearest
path index ``idx``, the physics step counter ``step`` and the time ``t``.

Optionally an ``Uncertainty`` object (src/components/uncertainty) can be given.
Then the agent receives the *estimated* state (noisy sensors / odometry), its
commands pass through the servo and motor models, the plant parameters are
randomised and external disturbances are applied. The error metric and the lap
statistics always use the *true* state. Without it the loop is exactly the
nominal one.

The runner handles the MuJoCo model, the interactive viewer (or headless
mode), lap tracking with the shared lateral-error metric, GIF recording, the
worst-lap figure and a time-series log returned as a dict.
"""

import argparse
import os
import time

import numpy as np
import mujoco

from src.components.course.path_tools import (build_arclength, lateral_error,
                                              nearest_index_local, LapTracker)
from src.components.vehicle import mujoco_car as car


def standard_arguments(description):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--headless", action="store_true", help="run without the interactive viewer")
    p.add_argument("--time", type=float, default=None,
                   help="simulated time in seconds (default: until the viewer is closed; 60 s headless)")
    p.add_argument("--gif", type=str, default=None, help="record an animated GIF to this file")
    p.add_argument("--no-plot", action="store_true", help="do not show the worst-lap figure")
    p.add_argument("--quiet", action="store_true", help="less console output")
    return p


class SimulationRunner:
    def __init__(self, agent, path, name, title, track_rgba=(0.2, 0.8, 0.2, 0.6),
                 track_stride=4, log_period=0.5, uncertainty=None):
        self.agent = agent
        self.path = path
        self.name = name
        self.title = title
        self.track_rgba = np.array(track_rgba)
        self.track_stride = track_stride
        self.log_period = log_period

        self.model = mujoco.MjModel.from_xml_path(car.MODEL_PATH)
        self.data = mujoco.MjData(self.model)
        self.dt = self.model.opt.timestep
        self.unc = uncertainty
        self.plant_factors = self.unc.apply_to_model(self.model) if self.unc is not None else None

        self.s_acc, self.length = build_arclength(path)
        self.start_pos = path[0]
        self.start_yaw = np.arctan2(path[1, 1] - path[0, 1], path[1, 0] - path[0, 0])

    # ------------------------------------------------------------------
    def _reset(self):
        car.set_initial_pose(self.data, self.start_pos, self.start_yaw)
        self.agent.reset()
        self.idx = 0
        self.idx_est = 0
        if self.unc is not None:
            mujoco.mj_forward(self.model, self.data)
            self.unc.reset(self.data)
        self.step_count = 0
        self.laps.reset()

    def _control_step(self):
        x, y, yaw, v = car.rear_axle_pose(self.data)              # true state
        self.idx = nearest_index_local(np.array([x, y]), self.path, self.idx, window=15)
        e_lat = lateral_error(self.path, self.idx, x, y, yaw)
        self.laps.update(self.idx, x, y, e_lat)

        if self.unc is None:
            xe, ye, yawe, ve, idx_e = x, y, yaw, v, self.idx
        else:                                                     # what the controller sees
            xe, ye, yawe, ve = self.unc.measure(self.data)
            self.idx_est = nearest_index_local(np.array([xe, ye]), self.path, self.idx_est, window=15)
            idx_e = self.idx_est

        obs = dict(x=xe, y=ye, yaw=yawe, v=ve, idx=idx_e, step=self.step_count, t=self.data.time)
        delta, torque = self.agent.step(obs)
        if self.unc is None:
            delta_a, torque_a = delta, torque
        else:
            delta_a, torque_a = self.unc.actuate(delta, torque)
            self.unc.disturb(self.data, yaw)
        car.apply_controls(self.data, delta_a, torque_a)
        self.step_count += 1

        log = self.log
        log["t"].append(self.data.time); log["x"].append(x); log["y"].append(y)
        log["yaw"].append(yaw); log["v"].append(v)
        log["delta"].append(delta); log["torque"].append(torque); log["e_lat"].append(e_lat)
        log["x_est"].append(xe); log["y_est"].append(ye); log["yaw_est"].append(yawe)
        log["v_est"].append(ve); log["delta_applied"].append(delta_a)
        log["torque_applied"].append(torque_a)

        if self.verbose and self.data.time + 1e-9 >= self._next_print:
            self._next_print += self.log_period
            print(f"[{self.name}] t={self.data.time:6.2f}s | v={v:.2f} m/s | "
                  f"steer={np.rad2deg(delta):6.1f} deg | torque={torque:7.4f} N*m | "
                  f"e_lat={e_lat * 100:6.2f} cm")
        if self.recorder is not None:
            self.recorder.update(self.data, x, y, yaw, v, delta, e_lat)

    def _diverged(self):
        """True if MuJoCo reported a numerical instability (the run is stopped)."""
        w = self.data.warning
        bad = sum(w[i].number for i in (mujoco.mjtWarning.mjWARN_BADQACC, mujoco.mjtWarning.mjWARN_BADQVEL,
                                        mujoco.mjtWarning.mjWARN_BADQPOS))
        if bad and self.unstable_time is None:
            self.unstable_time = float(self.log["t"][-1])
            if self.verbose:
                print(f"[{self.name}] simulation became unstable at t = {self.unstable_time:.2f} s - stopped")
        return bool(bad)

    def _draw_track(self, viewer):
        scn = viewer.user_scn
        scn.ngeom = 0
        for pt in self.path[::self.track_stride]:
            mujoco.mjv_initGeom(scn.geoms[scn.ngeom], type=mujoco.mjtGeom.mjGEOM_SPHERE,
                                size=[0.012, 0, 0], pos=np.array([pt[0], pt[1], 0.003]),
                                mat=np.eye(3).flatten(), rgba=self.track_rgba)
            scn.ngeom += 1

    # ------------------------------------------------------------------
    def run(self, sim_time=None, headless=False, gif=None, plot=True, verbose=True,
            figure_path=None, progress=None, video_speedup=2.0):
        """Run the simulation and return a results dict.

        ``progress``: optional function called with the completed fraction (0-1)
        about every 1 % of a headless run (used by the web platform).
        ``video_speedup``: simulated seconds per second of the recorded GIF/MP4
        (2 = double speed, 1 = real time).
        """
        self.verbose = verbose
        self.laps = LapTracker(self.s_acc, self.length, verbose=verbose)
        self.log = {k: [] for k in ("t", "x", "y", "yaw", "v", "delta", "torque", "e_lat",
                                    "x_est", "y_est", "yaw_est", "v_est",
                                    "delta_applied", "torque_applied")}
        self._next_print = 0.0
        self.unstable_time = None
        self.recorder = None
        if gif:
            from src.components.visualization.recorder import GifRecorder
            os.makedirs(os.path.dirname(os.path.abspath(gif)), exist_ok=True)
            self.recorder = GifRecorder(self.model, self.path, self.title, self.track_rgba,
                                        speedup=video_speedup, stream_to=gif)

        self._reset()
        if headless or gif:
            n_steps = int(round((sim_time or 60.0) / self.dt))
            every = max(1, n_steps // 100)
            for i in range(n_steps):
                self._control_step()
                mujoco.mj_step(self.model, self.data)
                if self._diverged():
                    break
                if progress is not None and (i + 1) % every == 0:
                    progress((i + 1) / n_steps)
        else:
            import mujoco.viewer as mj_viewer
            t_prev = -1.0
            with mj_viewer.launch_passive(self.model, self.data) as viewer:
                try:
                    while viewer.is_running():
                        wall = time.time()
                        # viewer "reset" puts the car at the world origin with t = 0
                        if self.data.time < t_prev or (self.data.time == 0.0 and self.step_count > 0):
                            self._reset()
                        t_prev = self.data.time
                        self._draw_track(viewer)
                        self._control_step()
                        mujoco.mj_step(self.model, self.data)
                        viewer.sync()
                        if sim_time is not None and self.data.time >= sim_time:
                            break
                        left = self.dt - (time.time() - wall)
                        if left > 0:
                            time.sleep(left)
                except KeyboardInterrupt:
                    print("\nSimulation interrupted (Ctrl+C).")

        if self.recorder is not None:
            os.makedirs(os.path.dirname(os.path.abspath(gif)), exist_ok=True)
            self.recorder.save(gif)

        results = {k: np.array(v) for k, v in self.log.items()}
        results.update(lap_rms=list(self.laps.lap_rms), worst_rms=self.laps.worst_rms,
                       worst_lap=self.laps.worst_lap, worst_traj=self.laps.worst_traj,
                       path=self.path, title=self.title, plant_factors=self.plant_factors,
                       unstable_time=self.unstable_time)

        if self.laps.worst_traj is not None and (plot or figure_path):
            from src.components.visualization.plots import plot_worst_lap
            plot_worst_lap(self.path, self.laps.worst_traj, self.laps.worst_lap,
                           self.laps.worst_rms, self.title, filename=figure_path, show=plot)
        elif self.laps.worst_traj is None and verbose:
            print("No full lap completed - no worst-lap figure "
                  "(let the simulation run at least one full lap of the figure-eight).")
        return results
