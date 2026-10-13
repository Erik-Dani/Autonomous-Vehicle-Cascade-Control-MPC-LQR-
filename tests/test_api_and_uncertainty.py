"""Configuration files, high-level API and uncertainty models."""

import glob
import os

import numpy as np
import pytest

from src.api import default_config, load_config, simulate, summarize, save_results, load_timeseries
from src.components.uncertainty import DEFAULTS, Uncertainty
from src.components.uncertainty.actuators import MotorModel, ServoModel
from src.components.uncertainty.sensors import AS5600Encoder, Gyroscope
from src.components.vehicle.mujoco_car import REPO_ROOT, WHEEL_RADIUS
from src.simulations.cascade_mpc_lqr import cascade_mpc_lqr
from src.simulations.lqr_tracking import lqr_tracking

CONFIGS = sorted(glob.glob(os.path.join(REPO_ROOT, "configs", "*.yaml")))


# ---------------- configuration ----------------
@pytest.mark.parametrize("path", CONFIGS, ids=os.path.basename)
def test_every_config_file_loads(path):
    cfg = load_config(path)
    assert cfg["controller"] in ("lqr", "mpc", "cascade")
    assert set(cfg) == {"controller", "sim", "track", "params", "uncertainty"}


def test_unknown_key_is_reported():
    with pytest.raises(KeyError, match="horizn"):
        load_config({"controller": "cascade", "params": {"horizn": 5}})


def test_defaults_are_filled_in():
    cfg = load_config({"controller": "mpc", "params": {"weights": {"Q_v": 9.0}}})
    assert cfg["params"]["weights"]["Q_v"] == 9.0
    assert cfg["params"]["weights"]["Q_pos"] == default_config("mpc")["params"]["weights"]["Q_pos"]
    assert cfg["uncertainty"]["enabled"] is False


@pytest.mark.parametrize("module, cfg", [(lqr_tracking, "configs/lqr.yaml"),
                                         (cascade_mpc_lqr, "configs/cascade.yaml")])
def test_config_reproduces_the_script_exactly(module, cfg):
    a = module.make_runner().run(sim_time=2.0, headless=True, plot=False, verbose=False)
    b = simulate(cfg, time=2.0)
    for k in ("x", "y", "v", "delta", "torque"):
        assert np.array_equal(a[k], b[k]), k
    assert b["plant_factors"] is None


def test_text_results_round_trip(tmp_path):
    res = simulate("configs/cascade.yaml", time=1.0)
    save_results(res, tmp_path)
    for f in ("timeseries.csv", "summary.json", "config.yaml"):
        assert (tmp_path / f).exists()
    ts = load_timeseries(tmp_path / "timeseries.csv")
    assert np.allclose(ts["x"], res["x"], atol=1e-6)
    assert load_config(str(tmp_path / "config.yaml")) == res["config"]


# ---------------- sensors ----------------
def test_gyro_noise_matches_datasheet_rms():
    g = Gyroscope(np.random.default_rng(0), noise_density_dps=0.005, bandwidth_hz=100.0, bias_std_dps=0.0)
    samples = np.array([g.read(0.0) for _ in range(20000)])
    assert np.rad2deg(samples.std()) == pytest.approx(0.05, rel=0.05)     # 0.05 deg/s RMS


def test_gyro_bias_is_constant_within_a_run():
    g = Gyroscope(np.random.default_rng(1), noise_density_dps=0.0, bias_std_dps=0.05)
    assert g.read(0.0) == g.read(0.0) != 0.0


def test_encoder_quantisation_and_speed():
    enc = AS5600Encoder(np.random.default_rng(0), bits=12, speed_window=5, dt=0.002)
    res = 2 * np.pi / 4096
    assert enc.read_angle(0.3) / res == pytest.approx(round(0.3 / res))
    omega = 15.0                                    # rad/s  -> 0.225 m/s at r = 15 mm
    speeds = [enc.wheel_speed(omega * 0.002 * k) for k in range(50)]
    assert speeds[-1] == pytest.approx(omega * WHEEL_RADIUS, rel=0.02)


# ---------------- actuators ----------------
def test_servo_holds_command_between_pwm_frames():
    s = ServoModel(dt=0.002, update_rate_hz=50, deadband_deg=0.0, max_speed_dps=1e9)
    out = [s(0.1 if k < 3 else 0.2) for k in range(12)]
    assert out[0] == pytest.approx(0.1) and out[9] == pytest.approx(0.1)   # held for 10 steps
    assert out[10] == pytest.approx(0.2)                                     # next frame


def test_servo_deadband_and_rate_limit():
    s = ServoModel(dt=0.002, update_rate_hz=0, deadband_deg=1.0, max_speed_dps=600.0)
    assert s(np.deg2rad(0.5)) == 0.0                                         # inside the dead band
    assert s(np.deg2rad(20.0)) == pytest.approx(np.deg2rad(600.0) * 0.002)   # rate limited


def test_motor_delay():
    m = MotorModel(np.random.default_rng(0), noise_rel=0.0, delay_steps=2)
    assert [m(v) for v in (1.0, 2.0, 3.0)] == [0.0, 0.0, 1.0]


# ---------------- full digital twin ----------------
def test_noise_is_reproducible_with_the_seed():
    a = simulate("configs/cascade_digital_twin.yaml", time=1.0, seed=3)
    b = simulate("configs/cascade_digital_twin.yaml", time=1.0, seed=3)
    c = simulate("configs/cascade_digital_twin.yaml", time=1.0, seed=4)
    assert np.array_equal(a["x"], b["x"])
    assert not np.array_equal(a["x"], c["x"])
    assert a["plant_factors"] != c["plant_factors"]


def test_plant_parameters_are_randomised():
    import mujoco
    from src.components.vehicle.mujoco_car import MODEL_PATH
    model = mujoco.MjModel.from_xml_path(MODEL_PATH)
    m0 = float(model.body("chassis").mass[0])
    cfg = load_config("configs/cascade_digital_twin.yaml")["uncertainty"]
    f = Uncertainty(cfg, 0.002, seed=0).apply_to_model(model)
    assert float(model.body("chassis").mass[0]) == pytest.approx(m0 * f["mass"])


def test_odometry_with_ideal_sensors_follows_the_true_pose():
    u = {"enabled": True, "estimator": "odometry", "servo": {"enabled": False},
         "encoder": {"bits": 20}, "gyro": {"noise_density_dps": 0.0, "bias_std_dps": 0.0}}
    res = simulate({"controller": "cascade", "uncertainty": u}, time=5.0)
    err = np.hypot(res["x_est"] - res["x"], res["y_est"] - res["y"])
    assert err.max() < 0.05                       # < 5 cm after 5 s (wheel slip only)
    assert summarize(res)["unstable_at_s"] is None


def test_defaults_keep_the_twin_disabled():
    assert DEFAULTS["enabled"] is False
