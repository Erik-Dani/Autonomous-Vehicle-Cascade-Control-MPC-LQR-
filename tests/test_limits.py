"""Allowed ranges of the parameters (app/limits.py)."""

import glob
import os

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient  # noqa: E402

from app import limits  # noqa: E402
from app.jobs import JobManager  # noqa: E402
from app.main import create_app  # noqa: E402
from app.ui import FIELDS, TRACK_FIELDS, TWIN_FIELDS  # noqa: E402
from src.api import load_config, simulate, summarize  # noqa: E402
from src.components.vehicle.mujoco_car import REPO_ROOT  # noqa: E402


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    jobs = JobManager(results_dir=str(tmp_path_factory.mktemp("lim")), workers=1, executor="thread")
    with TestClient(create_app(jobs)) as c:
        yield c


def test_every_form_field_has_a_range():
    for controller, spec in FIELDS.items():
        for path, _ in spec:
            assert path in limits.PARAMS[controller]
    for path, _ in TWIN_FIELDS:
        assert path in limits.TWIN
    for spec in TRACK_FIELDS.values():
        for path, _ in spec:
            assert path in limits.TRACK


@pytest.mark.parametrize("config", sorted(glob.glob(os.path.join(REPO_ROOT, "configs", "*.yaml"))))
def test_default_values_are_inside_the_ranges(config):
    assert limits.violations(load_config(config)) == []


@pytest.mark.parametrize("body", [
    {"controller": "cascade", "params": {"Qi": -1}},
    {"controller": "cascade", "params": {"R": 0.0}},
    {"controller": "lqr", "params": {"Q": [12, 0.1, 15, 1]}},
    {"controller": "lqr", "params": {"max_torque": 0.2}},
    {"controller": "mpc", "params": {"horizon": 3}},
    {"controller": "mpc", "params": {"v_min_profile": 0.4, "v_max_profile": 0.3}},
    {"controller": "cascade", "scenario": "digital_twin", "uncertainty": {"servo": {"update_rate_hz": -5}}},
    {"controller": "cascade", "uncertainty": {"estimator": "gps"}},
    {"controller": "cascade", "track": {"shape": "circle", "radius": -1}},
])
def test_values_out_of_range_are_rejected(client, body):
    r = client.post("/api/experiments", json=body)
    assert r.status_code == 422 and "out of range" in r.text


def test_ranges_in_form_help_and_api(client):
    fields = client.get("/form-fields", params={"controller": "mpc"}).text
    assert 'name="params.horizon"' in fields and 'min="6"' in fields
    assert "Valores permitidos" in client.get("/help", params={"controller": "cascade"}).text
    assert client.get("/api/controllers").json()["mpc"]["limits"]["params.horizon"]["min"] == 6
    r = client.post("/experiments", data={"controller": "cascade", "scenario": "nominal", "shape": "figure_eight",
                                           "time": "5", "seed": "0", "params.Qi": "-3"})
    assert "«LQI: peso de la integral» debe ser ≥ 0" in r.text


def _minimum_cases():
    cases = []
    for controller, spec in FIELDS.items():
        base = load_config(f"configs/{controller}.yaml")["params"]
        for path, _ in spec:
            lo = limits.PARAMS[controller][path][0]
            key = path.split(".")[1:]
            if isinstance(lo, list):
                for i, x in enumerate(lo):
                    value = list(base[key[0]])
                    value[i] = x
                    cases.append((controller, key[0], value))
            else:
                over = lo
                for k in reversed(key[1:]):
                    over = {k: over}
                cases.append((controller, key[0], over))
    return cases


@pytest.mark.parametrize("controller, key, value", _minimum_cases())
def test_each_tested_minimum_works(controller, key, value):
    """At its minimum (others at default) the car follows the figure-eight for 30 s."""
    s = summarize(simulate(f"configs/{controller}.yaml", time=30, overrides={"params": {key: value}}))
    assert s["lost_track_at_s"] is None and s["unstable_at_s"] is None
    assert s["max_abs_error_cm"] <= 10 and s["mean_speed"] >= 0.05
