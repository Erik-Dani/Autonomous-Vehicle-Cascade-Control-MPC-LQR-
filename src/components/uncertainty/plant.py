"""
Plant uncertainty: parameter variation of the MuJoCo model (sampled once per
run) and external disturbances (sampled every step).

* ``mass_std``          - relative std of the chassis mass.
* ``friction_std``      - relative std of the tyre sliding friction.
* ``motor_gain_std``    - relative std of the motor gear, i.e. of the effective
                          torque-to-acceleration gain eta.
* ``lateral_force_std`` - std [N] of a lateral force on the chassis that follows
                          a first-order Gauss-Markov process with time constant
                          ``force_tau`` (gusts, floor slope, cable drag...).
"""

import numpy as np

WHEEL_GEOMS = ("wheel_rl_geom", "wheel_rr_geom", "wheel_fl_geom", "wheel_fr_geom")
MOTORS = ("motor_l", "motor_r")


class PlantUncertainty:
    def __init__(self, rng, mass_std=0.0, friction_std=0.0, motor_gain_std=0.0,
                 lateral_force_std=0.0, force_tau=1.0):
        self.rng = rng
        self.mass_std, self.friction_std, self.motor_gain_std = mass_std, friction_std, motor_gain_std
        self.force_std, self.force_tau = lateral_force_std, force_tau
        self.applied = {}

    def _scale(self, std):
        return float(max(1.0 + self.rng.normal(0.0, std), 0.1)) if std > 0 else 1.0

    def apply_to_model(self, model):
        """Randomise the model parameters in place; returns the factors used."""
        f_mass, f_fric, f_gain = (self._scale(self.mass_std), self._scale(self.friction_std),
                                  self._scale(self.motor_gain_std))
        model.body("chassis").mass[0] *= f_mass
        for g in WHEEL_GEOMS:
            model.geom(g).friction[0] *= f_fric
        for a in MOTORS:
            model.actuator(a).gear[0] *= f_gain
        self.applied = dict(mass=f_mass, friction=f_fric, motor_gain=f_gain)
        self._chassis = model.body("chassis").id
        return self.applied

    def reset(self):
        self.force = 0.0

    def disturb(self, data, yaw, dt):
        """Lateral force (vehicle frame) as a Gauss-Markov process."""
        if self.force_std <= 0:
            return
        a = np.exp(-dt / self.force_tau)
        self.force = a * self.force + self.force_std * np.sqrt(1 - a * a) * self.rng.normal()
        data.xfrc_applied[self._chassis, 0] = -np.sin(yaw) * self.force
        data.xfrc_applied[self._chassis, 1] = np.cos(yaw) * self.force
