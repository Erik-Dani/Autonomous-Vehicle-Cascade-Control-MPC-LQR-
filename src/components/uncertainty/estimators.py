"""
State estimators: what the controller believes the state is.

* ``IdealEstimator`` - true rear-axle pose plus optional white Gaussian noise
  on each channel (a generic "noisy measurement" model).
* ``OdometryEstimator`` - dead reckoning with the sensors that the real car
  actually has: yaw integrated from the gyroscope and distance from the
  AS5600 wheel encoder. It starts at the true initial pose and accumulates
  drift, exactly like an on-board estimator without absolute positioning.
"""

import numpy as np

from src.components.vehicle import mujoco_car as car
from src.components.uncertainty.sensors import AS5600Encoder, Gyroscope


class IdealEstimator:
    def __init__(self, rng, pos_std=0.0, yaw_std_deg=0.0, v_std=0.0):
        self.rng = rng
        self.pos_std, self.yaw_std, self.v_std = pos_std, np.deg2rad(yaw_std_deg), v_std

    def reset(self, data):
        pass

    def _n(self, s):
        return self.rng.normal(0.0, s) if s > 0 else 0.0

    def estimate(self, data, dt):
        x, y, yaw, v = car.rear_axle_pose(data)
        return (x + self._n(self.pos_std), y + self._n(self.pos_std),
                yaw + self._n(self.yaw_std), max(v + self._n(self.v_std), 0.0))


class OdometryEstimator:
    def __init__(self, rng, encoder_cfg, gyro_cfg, dt):
        self.encoder = AS5600Encoder(rng, dt=dt, **encoder_cfg)
        self.gyro = Gyroscope(rng, **gyro_cfg)

    def reset(self, data):
        self.encoder.reset()
        self.gyro.reset()
        self.x, self.y, self.yaw, _ = car.rear_axle_pose(data)
        self.v = 0.0

    def estimate(self, data, dt):
        omega = self.gyro.read(car.gyro_z(data))
        v_left = self.encoder.wheel_speed(car.encoder_angle(data))
        # the encoder is on the rear-LEFT wheel: v_left = v - omega * half_track
        self.v = max(v_left + omega * car.HALF_TRACK, 0.0)
        self.yaw += omega * dt
        self.x += self.v * np.cos(self.yaw) * dt
        self.y += self.v * np.sin(self.yaw) * dt
        return self.x, self.y, self.yaw, self.v
