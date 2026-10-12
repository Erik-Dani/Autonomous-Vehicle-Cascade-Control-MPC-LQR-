"""
Identification of the torque-to-acceleration gain eta (a = eta * tau) of the
MuJoCo car, inside the real operating range of the vehicle (0.05-0.6 m/s).

Procedure (doc/1_vehicle_and_course.md, section 1.2):

* Test A - coast-down: the car is brought to an operating speed with a small
  torque and the torque is then cut. The relative speed loss over the window
  shows whether a drag term is needed in the longitudinal model.
* Test B - eta: from several operating speeds, small torque steps are applied
  and the initial slope dv/dt is measured over a short window
  (eta = (dv/dt) / tau). eta is the mean over all points.

An earlier calibration drove the car to 9-13 m/s with sustained torque; in that
regime MuJoCo's contact model stops dissipating energy correctly and the fit
gives a negative drag coefficient. Keeping the speeds and torques small avoids it.

Run:
    python src/simulations/calibrate_eta/calibrate_eta.py
"""

import os
import sys

import numpy as np
import mujoco

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..")))

from src.components.vehicle.mujoco_car import CHASSIS_HEIGHT, MODEL_PATH  # noqa: E402

# --- parameters -----------------------------------------------------------------
PRE_TORQUES = (0.003, 0.005)                    # bring the car to ~0.32 and ~0.53 m/s [N*m]
PRE_TIME = 0.4                                  # [s]
STEP_TORQUES = (0.002, 0.004, 0.006, 0.008)     # small torque steps [N*m]
STEP_WINDOW = 0.06                              # short measurement window [s]
COAST_TIME = 0.5                                # [s]


def reset_at_rest(model, data):
    mujoco.mj_resetData(model, data)
    data.qpos[2] = CHASSIS_HEIGHT
    data.qpos[3] = 1.0
    mujoco.mj_forward(model, data)


def run_torque(model, data, torque, duration):
    """Apply the same torque on both rear motors (straight steering); return (t, v)."""
    ts, vs = [], []
    for _ in range(int(round(duration / model.opt.timestep))):
        data.ctrl[:] = [0.0, 0.0, torque, torque]
        mujoco.mj_step(model, data)
        ts.append(data.time)
        vs.append(float(np.linalg.norm(data.qvel[0:2])))
    return np.array(ts), np.array(vs)


def coast_down(model, data, pre_torque=0.004, pre_time=0.5, coast_time=COAST_TIME):
    """Return (v_start, v_end, relative change) when the torque is cut."""
    reset_at_rest(model, data)
    run_torque(model, data, pre_torque, pre_time)
    _, v = run_torque(model, data, 0.0, coast_time)
    return v[0], v[-1], (v[-1] - v[0]) / v[0]


def eta_point(model, data, pre_torque, step_torque, pre_time=PRE_TIME, window=STEP_WINDOW):
    """Return (v0, dv/dt, eta) for one operating speed and one torque step."""
    reset_at_rest(model, data)
    _, v = run_torque(model, data, pre_torque, pre_time)
    t, v_step = run_torque(model, data, step_torque, window)
    dvdt = np.polyfit(t, v_step, 1)[0]
    return v[-1], dvdt, dvdt / step_torque


def calibrate(verbose=True):
    model = mujoco.MjModel.from_xml_path(MODEL_PATH)
    data = mujoco.MjData(model)

    v0, v1, rel = coast_down(model, data)
    if verbose:
        print("=" * 62)
        print("TEST A - coast-down (torque cut at operating speed)")
        print("=" * 62)
        print(f"v at cut-off: {v0:.4f} m/s | v after {COAST_TIME:.1f} s: {v1:.4f} m/s | "
              f"change: {rel * 100:+.3f} %")
        print("-> practically constant speed: no drag term needed in this range\n"
              if abs(rel) < 0.01 else "-> noticeable speed loss: consider a drag term\n")
        print("=" * 62)
        print("TEST B - eta from small torque steps")
        print("=" * 62)
        print(f"{'v0 [m/s]':>9} | {'tau [N*m]':>9} | {'dv/dt [m/s^2]':>13} | {'eta':>8}")
        print("-" * 50)

    etas = []
    for pre in PRE_TORQUES:
        for tau in STEP_TORQUES:
            v_start, dvdt, eta = eta_point(model, data, pre, tau)
            etas.append(eta)
            if verbose:
                print(f"{v_start:9.3f} | {tau:9.4f} | {dvdt:13.4f} | {eta:8.2f}")

    etas = np.array(etas)
    eta_mean, eta_std = float(etas.mean()), float(etas.std())
    if verbose:
        print("-" * 50)
        print(f"eta = {eta_mean:.1f}  (std = {eta_std:.2f}, relative dispersion = "
              f"{eta_std / eta_mean * 100:.2f} %)")
    return dict(eta=eta_mean, eta_std=eta_std, coast_change=rel, points=etas)


if __name__ == "__main__":
    calibrate()
