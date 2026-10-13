"""
Uncertainty models for the digital twin: sensors, state estimation, actuators
and plant. Everything is built from the ``uncertainty`` block of a YAML
configuration (see configs/ and doc/ARQUITECTURA.md) and is disabled by default.
"""

import numpy as np

from src.components.uncertainty.actuators import MotorModel, ServoModel
from src.components.uncertainty.estimators import IdealEstimator, OdometryEstimator
from src.components.uncertainty.plant import PlantUncertainty

DEFAULTS = {
    "enabled": False,
    "estimator": "ideal",                      # ideal | odometry
    "ideal": {"pos_std": 0.0, "yaw_std_deg": 0.0, "v_std": 0.0},
    "encoder": {"bits": 12, "noise_deg": 0.0, "speed_window": 5},
    "gyro": {"noise_density_dps": 0.005, "bandwidth_hz": 100.0, "bias_std_dps": 0.05},
    "servo": {"enabled": True, "update_rate_hz": 50.0, "deadband_deg": 1.0, "max_speed_dps": 600.0, "noise_deg": 0.0},
    "motor": {"noise_rel": 0.0, "delay_steps": 0},
    "plant": {"mass_std": 0.0, "friction_std": 0.0, "motor_gain_std": 0.0,
              "lateral_force_std": 0.0, "force_tau": 1.0},
}


class Uncertainty:
    """Bundle of estimator + actuator models + plant uncertainty for one run."""

    def __init__(self, cfg, dt, seed=0):
        self.cfg = cfg
        self.dt = dt
        self.rng = np.random.default_rng(seed)
        if cfg["estimator"] == "odometry":
            self.estimator = OdometryEstimator(self.rng, cfg["encoder"], cfg["gyro"], dt)
        elif cfg["estimator"] == "ideal":
            self.estimator = IdealEstimator(self.rng, **cfg["ideal"])
        else:
            raise ValueError(f"unknown estimator '{cfg['estimator']}' (use 'ideal' or 'odometry')")
        servo_cfg = {k: v for k, v in cfg["servo"].items() if k != "enabled"}
        self.servo = ServoModel(dt, rng=self.rng, **servo_cfg) if cfg["servo"]["enabled"] else None
        self.motor = MotorModel(self.rng, **cfg["motor"])
        self.plant = PlantUncertainty(self.rng, **cfg["plant"])

    def apply_to_model(self, model):
        return self.plant.apply_to_model(model)

    def reset(self, data):
        self.estimator.reset(data)
        if self.servo is not None:
            self.servo.reset()
        self.motor.reset()
        self.plant.reset()

    def measure(self, data):
        return self.estimator.estimate(data, self.dt)

    def actuate(self, delta, torque):
        return (self.servo(delta) if self.servo is not None else delta), self.motor(torque)

    def disturb(self, data, yaw):
        self.plant.disturb(data, yaw, self.dt)
