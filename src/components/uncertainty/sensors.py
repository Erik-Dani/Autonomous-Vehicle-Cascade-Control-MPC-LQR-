"""
Sensor models of the real car: AS5600 magnetic encoder on the rear-left wheel
and a MEMS IMU (gyroscope z axis).

Default values come from datasheets (see doc/ARQUITECTURA.md, section
"Modelo de incertidumbre"); they are estimates until replaced by measurements
of the real vehicle.

* AS5600 - 12-bit absolute angle (4096 counts per revolution). The wheel
  angle is quantised and the speed is obtained by finite differences over a
  window of ``speed_window`` simulation steps.
* Gyroscope - white noise with standard deviation ``noise_density *
  sqrt(bandwidth)`` (MPU-6050: 0.005 deg/s/sqrt(Hz), 0.05 deg/s RMS at a
  100 Hz digital low-pass bandwidth) plus a constant residual bias left after
  static calibration.
"""

import numpy as np

from src.components.vehicle.mujoco_car import WHEEL_RADIUS


class AS5600Encoder:
    def __init__(self, rng, bits=12, noise_deg=0.0, speed_window=5, dt=0.002):
        self.rng = rng
        self.resolution = 2.0 * np.pi / (2 ** bits)       # [rad / count]
        self.noise = np.deg2rad(noise_deg)
        self.window = int(speed_window)
        self.dt = dt
        self.reset()

    def reset(self):
        self._angles = []

    def read_angle(self, true_angle):
        """Quantised (and optionally noisy) wheel angle [rad], unwrapped."""
        a = true_angle + (self.rng.normal(0.0, self.noise) if self.noise > 0 else 0.0)
        return np.round(a / self.resolution) * self.resolution

    def wheel_speed(self, true_angle):
        """Linear wheel speed [m/s] from the angle difference over the window."""
        self._angles.append(self.read_angle(true_angle))
        if len(self._angles) > self.window + 1:
            self._angles.pop(0)
        if len(self._angles) < 2:
            return 0.0
        dtheta = self._angles[-1] - self._angles[0]
        return dtheta * WHEEL_RADIUS / ((len(self._angles) - 1) * self.dt)


class Gyroscope:
    def __init__(self, rng, noise_density_dps=0.005, bandwidth_hz=100.0, bias_std_dps=0.05):
        self.rng = rng
        self.sigma = np.deg2rad(noise_density_dps) * np.sqrt(bandwidth_hz)   # [rad/s]
        self.bias_std = np.deg2rad(bias_std_dps)
        self.reset()

    def reset(self):
        # one residual bias per run (what remains after static calibration)
        self.bias = self.rng.normal(0.0, self.bias_std) if self.bias_std > 0 else 0.0

    def read(self, true_rate):
        """Measured yaw rate [rad/s]."""
        noise = self.rng.normal(0.0, self.sigma) if self.sigma > 0 else 0.0
        return true_rate + self.bias + noise
