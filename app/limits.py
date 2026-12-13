"""
Allowed range of every parameter that can be changed from the platform.

Two kinds of limits:

* ``tested`` - minimum found by simulation: each parameter of the form was lowered
  one at a time (the others at their default value), on the figure-eight in the
  ideal scenario, during 30 s. A value counts as working if the car never leaves
  the path (error < 30 cm), the simulation stays stable, the largest lateral error
  is at most 10 cm and the car keeps moving (mean speed >= 0.05 m/s). The limit is
  the smallest value from which every tested value up to the default works.
* ``physical`` - limits that come from the car or from the mathematics: torque of
  the motors (+-0.098 N m), steering of the servo (0.52 rad ~ 30 deg), filter
  coefficients between 0 and 1, positive time steps, integer counts...

Each entry: ``path: (min, max, kind)``; ``None`` means no limit on that side. For
list parameters (Q and R of the pure LQR) min/max are lists, one value per element.
The tested minima were also re-run with relative perturbations of 1e-7 in the parameters,
which mimic the rounding differences between Linux and Windows or numpy/scipy versions; a
minimum is kept only if every repetition passes with a maximum error below about 8 cm.
The parameters of the digital twin only have physical limits: making the twin
"work" is not the point, it has to look like the real car (e.g. the 50 Hz servo).
"""

TORQUE = 0.098            # motor limit [N m]
STEER_DEG = 29.8          # servo limit (0.52 rad) [deg]

PARAMS = {
    "lqr": {
        "params.v_target": (0.1, None, "tested"),
        "params.eta": (1.0, None, "tested"),
        "params.max_torque": (0.005, TORQUE, "tested"),
        "params.lookahead": (0.045, None, "tested"),
        "params.Q": ([0.0, 0.7, 0.0, 0.0], None, "tested"),
        "params.R": ([0.25, 0.2], None, "tested"),
        "params.dt_control": (0.002, 0.1, "physical"),
        "params.max_steer_deg": (1.0, STEER_DEG, "physical"),
        "params.heading_lookahead": (0.001, None, "physical"),
        "params.steer_lpf": (0.01, 1.0, "physical"),
    },
    "mpc": {
        "params.horizon": (6, 40, "tested"),
        "params.eta": (2.5, None, "tested"),
        "params.v_max_profile": (0.1, None, "tested"),
        "params.v_min_profile": (0.05, None, "tested"),
        "params.weights.Q_pos": (0.0, None, "tested"),
        "params.weights.Q_yaw": (0.5, None, "tested"),
        "params.weights.Q_v": (0.0, None, "tested"),
        "params.weights.R_steer": (0.0, None, "tested"),
        "params.weights.R_accel": (0.0, None, "tested"),
        "params.weights.R_dsteer": (0.0, None, "tested"),
        "params.weights.R_daccel": (0.0, None, "tested"),
        "params.u_min": (-TORQUE, 0.0, "physical"),
        "params.u_max": (0.001, TORQUE, "physical"),
        "params.v_safety_limit": (0.1, None, "physical"),
        "params.decimation": (1, 100, "physical"),
        "params.v_floor_preview": (0.0, None, "physical"),
        "params.curvature_factor": (0.0, None, "physical"),
        "params.v_max_state": (0.1, None, "physical"),
        "params.steer_lpf": (0.01, 1.0, "physical"),
        "params.steer_slew_deg": (0.1, STEER_DEG, "physical"),
        "params.torque_lpf": (0.01, 1.0, "physical"),
    },
    "cascade": {
        "params.horizon": (1, 100, "tested"),
        "params.eta": (6.0, None, "tested"),
        "params.q_v": (0.2, None, "tested"),
        "params.r_u": (0.0, None, "tested"),
        "params.v_max_profile": (0.1, None, "tested"),
        "params.v_min_profile": (0.05, None, "tested"),
        "params.Q_lat": (0.0, None, "tested"),
        "params.Q_yaw": (0.0, None, "tested"),
        "params.Qi": (0.0, None, "tested"),
        "params.R": (0.02, None, "tested"),
        "params.lookahead_straight": (0.0025, None, "tested"),
        "params.lookahead_curve": (0.0, None, "tested"),
        "params.decimation": (1, 100, "physical"),
        "params.u_min": (-TORQUE, 0.0, "physical"),
        "params.u_max": (0.001, TORQUE, "physical"),
        "params.max_torque": (0.001, TORQUE, "physical"),
        "params.mu_s": (0.05, None, "physical"),
        "params.torque_lpf": (0.01, 1.0, "physical"),
        "params.curvature_factor": (0.0, None, "physical"),
        "params.max_slew_deg": (0.1, STEER_DEG, "physical"),
        "params.lpf_alpha": (0.01, 1.0, "physical"),
        "params.max_slew_deg_curve": (0.1, STEER_DEG, "physical"),
        "params.lpf_alpha_curve": (0.01, 1.0, "physical"),
        "params.curvature_ref_lookahead": (0.01, None, "physical"),
        "params.heading_lookahead_factor": (0.0, None, "physical"),
    },
}

TWIN = {
    "uncertainty.ideal.pos_std": (0.0, None, "physical"),
    "uncertainty.ideal.yaw_std_deg": (0.0, None, "physical"),
    "uncertainty.ideal.v_std": (0.0, None, "physical"),
    "uncertainty.encoder.bits": (4, 16, "physical"),
    "uncertainty.encoder.noise_deg": (0.0, None, "physical"),
    "uncertainty.encoder.speed_window": (1, 100, "physical"),
    "uncertainty.gyro.noise_density_dps": (0.0, None, "physical"),
    "uncertainty.gyro.bandwidth_hz": (1.0, None, "physical"),
    "uncertainty.gyro.bias_std_dps": (0.0, None, "physical"),
    "uncertainty.servo.update_rate_hz": (0.0, 500.0, "physical"),
    "uncertainty.servo.deadband_deg": (0.0, STEER_DEG, "physical"),
    "uncertainty.servo.max_speed_dps": (1.0, None, "physical"),
    "uncertainty.servo.noise_deg": (0.0, None, "physical"),
    "uncertainty.motor.noise_rel": (0.0, 1.0, "physical"),
    "uncertainty.motor.delay_steps": (0, 500, "physical"),
    "uncertainty.plant.mass_std": (0.0, 0.5, "physical"),
    "uncertainty.plant.friction_std": (0.0, 0.5, "physical"),
    "uncertainty.plant.motor_gain_std": (0.0, 0.5, "physical"),
    "uncertainty.plant.lateral_force_std": (0.0, None, "physical"),
    "uncertainty.plant.force_tau": (0.01, None, "physical"),
}
TRACK = {
    "track.scale": (0.1, None, "physical"),
    "track.radius": (0.15, None, "physical"),
    "track.semi_axis_x": (0.1, None, "physical"),
    "track.semi_axis_y": (0.1, None, "physical"),
    "track.waves": (0, 40, "physical"),
    "track.amplitude": (0.0, None, "physical"),
    "track.num_points": (50, 5000, "physical"),
}
ESTIMATORS = ("ideal", "odometry")


def bounds(controller, path):
    """``(min, max, kind)`` of a parameter, or ``None`` if it has no limits."""
    return PARAMS.get(controller, {}).get(path) or TWIN.get(path) or TRACK.get(path)


def _get(cfg, path):
    for k in path.split("."):
        cfg = cfg[k]
    return cfg


def violations(cfg):
    """List of ``(path, value, min, max)`` for every value of ``cfg`` outside its range."""
    out = []
    table = {**PARAMS[cfg["controller"]], **TWIN, **TRACK}
    for path, (lo, hi, _) in table.items():
        try:
            value = _get(cfg, path)
        except KeyError:
            continue
        values = value if isinstance(value, list) else [value]
        los = lo if isinstance(lo, list) else [lo] * len(values)
        his = hi if isinstance(hi, list) else [hi] * len(values)
        for i, (v, a, b) in enumerate(zip(values, los, his)):
            if (a is not None and v < a) or (b is not None and v > b):
                out.append((path + (f"[{i}]" if isinstance(value, list) else ""), v, a, b))
    p = cfg["params"]
    if "v_min_profile" in p and p["v_min_profile"] > p["v_max_profile"]:
        out.append(("params.v_min_profile", p["v_min_profile"], None, p["v_max_profile"]))
    if cfg["uncertainty"].get("estimator") not in ESTIMATORS:
        out.append(("uncertainty.estimator", cfg["uncertainty"].get("estimator"), None, None))
    return out


def describe(lo, hi, lang="es"):
    """Range as text: '≥ 0.1', '≤ 0.098', 'entre 0.002 y 0.098' ('between ... and ...' in English)."""
    fmt = lambda x: "[" + ", ".join(f"{v:g}" for v in x) + "]" if isinstance(x, list) else f"{x:g}"
    if lo is not None and hi is not None:
        return f"entre {fmt(lo)} y {fmt(hi)}" if lang == "es" else f"between {fmt(lo)} and {fmt(hi)}"
    if lo is not None:
        return f"≥ {fmt(lo)}"
    if hi is not None:
        return f"≤ {fmt(hi)}"
    return "sin límite" if lang == "es" else "a valid value"
