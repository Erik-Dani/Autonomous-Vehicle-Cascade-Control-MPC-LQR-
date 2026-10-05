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
