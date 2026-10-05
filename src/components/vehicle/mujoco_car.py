"""
Interface to the MuJoCo Ackermann car (``models/ackermann_car.xml``).

Geometry (from the XML): rear axle at x = -0.035 m and front axle at
x = +0.035 m from the chassis origin, so the free joint (``data.qpos``) sits
at the mid-point between axles (CG). The kinematic bicycle model used by the
controllers is referenced to the **rear axle**, hence ``rear_axle_pose``.

Actuators: ``ctrl[0:2]`` steering servos (position, +-0.52 rad),
``ctrl[2:4]`` rear-wheel DC motors (torque, +-0.098 N*m).
"""

import os

import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
MODEL_PATH = os.path.join(REPO_ROOT, "models", "ackermann_car.xml")

LR = 0.035          # CG -> rear axle [m]
WHEELBASE = 0.070   # [m]
STEER_LIMIT = 0.52  # [rad] (+-30 deg)
TORQUE_LIMIT = 0.098  # [N*m]
CHASSIS_HEIGHT = 0.018


def get_yaw(data):
    """Yaw angle from the free-joint quaternion (w, x, y, z)."""
    w, x, y, z = data.qpos[3:7]
    return np.arctan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def set_initial_pose(data, position, yaw):
    """Place the car at ``position`` with heading ``yaw`` and zero velocity."""
    data.qpos[0:2] = position
    data.qpos[2] = CHASSIS_HEIGHT
    data.qpos[3] = np.cos(yaw / 2.0)
    data.qpos[4] = 0.0
    data.qpos[5] = 0.0
    data.qpos[6] = np.sin(yaw / 2.0)
    data.qvel[:] = 0.0


def rear_axle_pose(data):
    """Return ``(x, y, yaw, v)`` measured at the rear axle."""
    yaw = get_yaw(data)
    v = float(np.linalg.norm(data.qvel[0:2]))
    x = data.qpos[0] - LR * np.cos(yaw)
    y = data.qpos[1] - LR * np.sin(yaw)
    return x, y, yaw, v


def apply_controls(data, steering, torque):
    """Same steering angle on both servos and same torque on both rear motors."""
    data.ctrl[0] = steering
    data.ctrl[1] = steering
    data.ctrl[2] = torque
    data.ctrl[3] = torque
