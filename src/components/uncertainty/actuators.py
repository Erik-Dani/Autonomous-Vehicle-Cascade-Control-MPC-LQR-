"""
Actuator models.

* Steering servo (SG90-like): the PWM command is refreshed only at
  ``update_rate_hz`` (50 Hz -> 20 ms zero-order hold), changes smaller than the
  dead band are ignored, and the commanded angle cannot move faster than the
  rated speed (0.1 s / 60 deg at 4.8 V).
* Drive motors: multiplicative Gaussian noise on the torque and an optional
  delay of ``delay_steps`` simulation steps.
"""

from collections import deque

import numpy as np


class ServoModel:
    def __init__(self, dt, update_rate_hz=50.0, deadband_deg=1.0, max_speed_dps=600.0, noise_deg=0.0,
                 rng=None):
        self.dt = dt
        self.period = max(1, int(round(1.0 / (update_rate_hz * dt)))) if update_rate_hz else 1
        self.deadband = np.deg2rad(deadband_deg)
        self.max_step = np.deg2rad(max_speed_dps) * dt
        self.noise = np.deg2rad(noise_deg)
        self.rng = rng
        self.reset()

    def reset(self):
        self.target = 0.0      # last PWM command accepted
        self.output = 0.0      # angle sent to the MuJoCo position servo
        self.k = 0

    def __call__(self, command):
        if self.k % self.period == 0 and abs(command - self.target) > self.deadband:
            self.target = command
        self.k += 1
        self.output += float(np.clip(self.target - self.output, -self.max_step, self.max_step))
        noise = self.rng.normal(0.0, self.noise) if (self.noise > 0 and self.rng is not None) else 0.0
        return self.output + noise


class MotorModel:
    def __init__(self, rng, noise_rel=0.0, delay_steps=0):
        self.rng = rng
        self.noise_rel = noise_rel
        self.delay = int(delay_steps)
        self.reset()

    def reset(self):
        self.buffer = deque([0.0] * self.delay)

    def __call__(self, torque):
        if self.noise_rel > 0:
            torque = torque * (1.0 + self.rng.normal(0.0, self.noise_rel))
        if self.delay:
            self.buffer.append(torque)
            torque = self.buffer.popleft()
        return torque
