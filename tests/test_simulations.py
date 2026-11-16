"""Short headless closed-loop runs of the three examples (smoke + sanity tests)."""

import numpy as np
import pytest

from src.simulations.lqr_tracking import lqr_tracking
from src.simulations.mpc_tracking import mpc_tracking
from src.simulations.cascade_mpc_lqr import cascade_mpc_lqr


@pytest.mark.parametrize("module, sim_time, max_err_cm", [
    (lqr_tracking, 5.0, 2.0),
    (mpc_tracking, 5.0, 5.0),
    (cascade_mpc_lqr, 5.0, 3.0),
])
def test_closed_loop_tracks_the_path(module, sim_time, max_err_cm):
    r = module.make_runner().run(sim_time=sim_time, headless=True, plot=False, verbose=False)
    assert len(r["t"]) == int(round(sim_time / 0.002))
    for key in ("x", "y", "v", "delta", "torque", "e_lat"):
        assert np.all(np.isfinite(r[key])), key
    assert np.abs(r["e_lat"]).max() * 100 < max_err_cm
    assert r["v"][-500:].mean() > 0.1                  # the car is actually moving
    assert np.all(np.abs(r["delta"]) <= 0.52 + 1e-9)
    assert np.all(np.abs(r["torque"]) <= 0.098)


def test_eta_calibration_reproduces_documented_value():
    from src.simulations.calibrate_eta.calibrate_eta import calibrate
    r = calibrate(verbose=False)
    assert 255.0 < r["eta"] < 267.0                 # doc: eta ~= 260.8
    assert r["eta_std"] / r["eta"] < 0.01           # dispersion well below 1 %
    assert abs(r["coast_change"]) < 0.01            # no drag term needed


@pytest.mark.parametrize("shape", ["circle", "wavy_oval"])
def test_cascade_completes_a_lap_on_other_courses(shape):
    from src.api import simulate, summarize
    s = summarize(simulate("configs/cascade.yaml", time=40, overrides={"track": {"shape": shape}}))
    assert s["laps"] >= 1 and s["lost_track_at_s"] is None and s["mean_lap_rms_cm"] < 3.0


def test_tuned_lqr_follows_the_path_in_the_digital_twin():
    """With max_torque 0.01 and v_target 0.45 the pure LQR works with the real sensors (seed 0)."""
    from src.api import simulate, summarize
    s = summarize(simulate("configs/lqr_digital_twin_tuned.yaml", time=40, seed=0))
    assert s["lost_track_at_s"] is None and s["unstable_at_s"] is None and s["rms_cm"] < 5
