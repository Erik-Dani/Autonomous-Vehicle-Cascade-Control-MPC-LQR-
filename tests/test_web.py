"""Tests of the web platform (app/): JSON API, validation, queue and pages."""

import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("fasthtml")

from fastapi.testclient import TestClient  # noqa: E402

from app.jobs import JobManager  # noqa: E402
from app.main import create_app  # noqa: E402
from app.schemas import ExperimentRequest, check_overrides  # noqa: E402


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    jobs = JobManager(results_dir=str(tmp_path_factory.mktemp("web")), workers=1, executor="thread")
    with TestClient(create_app(jobs)) as c:
        yield c


def _wait(client, job_id, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = client.get(f"/api/experiments/{job_id}").json()
        if s["state"] in ("done", "error"):
            return s
        time.sleep(0.2)
    raise TimeoutError(job_id)


# ------------------------------------------------------------------ validation
def test_check_overrides_types():
    base = {"a": 1, "b": 2.0, "c": [1.0, 2.0], "d": {"e": True}}
    assert check_overrides(base, {"a": 3.0, "b": 4, "c": [3, 4], "d": {"e": False}}, "p") == \
        {"a": 3, "b": 4.0, "c": [3.0, 4.0], "d": {"e": False}}
    for bad in ({"x": 1}, {"a": 1.5}, {"b": "1"}, {"b": float("nan")}, {"c": [1]}, {"d": {"e": 1}}):
        with pytest.raises(ValueError):
            check_overrides(base, bad, "p")


def test_request_limits():
    with pytest.raises(ValueError):
        ExperimentRequest(time=10_000)
    cfg = ExperimentRequest(controller="mpc", scenario="digital_twin", time=5, seed=3,
                            params={"horizon": 10}).build_config()
    assert cfg["params"]["horizon"] == 10 and cfg["sim"]["seed"] == 3
    assert cfg["uncertainty"]["enabled"]


# ------------------------------------------------------------------ JSON API
def test_health_and_controllers(client):
    assert client.get("/api/health").json()["ok"]
    ctrl = client.get("/api/controllers").json()
    assert set(ctrl) == {"lqr", "mpc", "cascade"}
    assert ctrl["cascade"]["nominal"]["params"]["eta"] == pytest.approx(260.8)
    assert ctrl["cascade"]["digital_twin"]["uncertainty"]["enabled"] is True


@pytest.mark.parametrize("body", [
    {"controller": "pid"},
    {"time": 0},
    {"time": 1e6},
    {"params": {"not_a_parameter": 1}},
    {"controller": "lqr", "params": {"Q": [1, 2]}},
    {"uncertainty": {"servo": {"update_rate_hz": "fast"}}},
])
def test_invalid_requests(client, body):
    assert client.post("/api/experiments", json=body).status_code == 422


def test_experiment_end_to_end(client):
    r = client.post("/api/experiments", json={"controller": "cascade", "time": 3,
                                              "params": {"Qi": 80}, "label": "test"})
    assert r.status_code == 202
    job_id = r.json()["id"]
    s = _wait(client, job_id)
    assert s["state"] == "done", s.get("error")
    assert s["summary"]["rms_cm"] < 5
    assert client.get(f"/api/experiments/{job_id}/files/config.yaml").text.count("Qi: 80") == 1
    csv = client.get(f"/api/experiments/{job_id}/files/timeseries.csv").text
    assert csv.startswith("t,x,y")
    assert client.get(f"/api/experiments/{job_id}/files/plot.svg").text.lstrip().startswith("<?xml")
    assert client.get(f"/api/experiments/{job_id}/files/request.json").status_code == 404
    assert any(e["id"] == job_id for e in client.get("/api/experiments").json())


def test_unknown_experiment(client):
    assert client.get("/api/experiments/abc123").status_code == 404
    assert client.get("/api/experiments/..%2F..%2Fetc").status_code == 404


# ------------------------------------------------------------------ pages
def test_pages(client):
    page = client.get("/").text
    assert "Nuevo experimento" in page and 'name="params.Qi"' in page
    twin = client.get("/form-fields", params={"controller": "lqr", "scenario": "digital_twin"}).text
    assert 'name="params.Q"' in twin and "uncertainty.servo.update_rate_hz" in twin
    assert client.get("/static/htmx.min.js").status_code == 200
    assert client.get("/static/../schemas.py").status_code == 404


def test_form_launch_and_result_page(client):
    form = {"controller": "lqr", "scenario": "nominal", "time": "2", "seed": "0", "label": "form",
            "params.v_target": "0.4", "params.eta": "8", "params.max_torque": "0.08",
            "params.lookahead": "0.05", "params.Q": "12, 35, 15, 1", "params.R": "12, 9"}
    r = client.post("/experiments", data=form, follow_redirects=False)
    assert r.status_code == 303
    job_id = r.headers["location"].rsplit("/", 1)[-1]
    assert _wait(client, job_id)["state"] == "done"
    req = client.get(f"/api/experiments/{job_id}/files/config.yaml").text
    assert "v_target: 0.4" in req
    assert "Terminado" in client.get(f"/experiments/{job_id}").text
    assert "form" in client.get("/experiments").text
    # copy of a previous experiment keeps the changed value
    assert 'value="0.4"' in client.get("/", params={"from": job_id}).text


def test_form_error_is_shown(client):
    r = client.post("/experiments", data={"controller": "cascade", "scenario": "nominal",
                                           "time": "5", "seed": "0", "params.Qi": "abc"})
    assert r.status_code == 200 and "No se pudo lanzar" in r.text


# ------------------------------------------------------------------ help
def test_help_texts_cover_every_form_field():
    from app import help as helptext
    from app.ui import FIELDS, SUMMARY, TWIN_FIELDS
    for controller, spec in FIELDS.items():
        assert set(helptext.PARAMS[controller]) == {path for path, _ in spec}
    assert set(helptext.TWIN) == {path for path, _ in TWIN_FIELDS}
    from app.ui import SHAPES, TRACK_FIELDS
    assert set(helptext.TRACK) == {path for spec in TRACK_FIELDS.values() for path, _ in spec}
    assert set(helptext.SHAPES) == set(SHAPES)
    assert {key for key, _ in helptext.RESULTS} == {key for key, _, _ in SUMMARY}
    for text in [*helptext.TWIN.values(), *(t for c in helptext.PARAMS.values() for t in c.values())]:
        assert text["what"] and text["up"] and text["down"]


@pytest.mark.parametrize("controller", ["lqr", "mpc", "cascade"])
def test_help_page(client, controller):
    from app.ui import FIELDS, TWIN_FIELDS
    page = client.get("/help", params={"controller": controller}).text
    for path, label in FIELDS[controller] + TWIN_FIELDS:
        assert path.split(".", 1)[1] in page
    assert 'id="parametros"' in page and 'id="resultados"' in page and "Semilla" in page


def test_help_links(client):
    assert 'href="/help"' in client.get("/experiments").text          # menu on every page
    assert client.get("/help", params={"controller": "pid"}).status_code == 200
    twin = client.get("/form-fields", params={"controller": "mpc", "scenario": "digital_twin"}).text
    assert "/help?controller=mpc#parametros" in twin and "/help?controller=mpc#gemelo" in twin
    assert 'title="Cuántas veces por segundo' in twin                  # tooltip of a parameter


# ------------------------------------------------------------------ courses
@pytest.mark.parametrize("track", [{"shape": "square"}, {"shape": "circle", "radius": 0.1},
                                   {"shape": "wavy_oval", "waves": 30}, {"radius": "big"}])
def test_invalid_tracks(client, track):
    assert client.post("/api/experiments", json={"track": track}).status_code == 422


def test_form_with_course(client):
    fields = client.get("/form-fields", params={"controller": "cascade", "shape": "wavy_oval"}).text
    assert 'name="track.waves"' in fields and 'name="track.scale"' not in fields
    r = client.post("/experiments", data={"controller": "cascade", "scenario": "nominal", "shape": "circle",
                                           "track.radius": "0.6", "time": "2", "seed": "0"},
                    follow_redirects=False)
    assert r.status_code == 303
    job_id = r.headers["location"].rsplit("/", 1)[-1]
    assert _wait(client, job_id)["state"] == "done"
    cfg = client.get(f"/api/experiments/{job_id}/files/config.yaml").text
    assert "shape: circle" in cfg and "radius: 0.6" in cfg
    assert "Circunferencia" in client.get("/experiments").text
    assert 'value="circle" selected' in client.get("/", params={"from": job_id}).text
    bad = client.post("/experiments", data={"controller": "cascade", "scenario": "nominal", "shape": "circle",
                                             "track.radius": "0.05", "time": "2", "seed": "0"})
    assert "No se pudo lanzar" in bad.text and "15 cm" in bad.text
