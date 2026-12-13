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
    page = client.get("/new").text
    assert "Nuevo experimento" in page and 'name="params.Qi"' in page
    assert 'name="controller" value="cascade" checked' in page
    lqr = client.get("/new", params={"controller": "lqr", "shape": "circle"}).text
    assert 'name="params.v_target"' in lqr and 'value="circle" checked' in lqr
    twin = client.get("/form-fields", params={"controller": "lqr", "scenario": "digital_twin"}).text
    assert 'name="params.Q"' in twin and "uncertainty.servo.update_rate_hz" in twin
    assert client.get("/static/htmx.min.js").status_code == 200
    assert client.get("/static/../schemas.py").status_code == 404
    for name in ("theme.css", "theme.js", "favicon.svg", "fonts/inter-latin-wght-normal.woff2", "media/lqr.mp4"):
        assert client.get(f"/static/{name}").status_code == 200


def test_home_page(client):
    home = client.get("/").text
    for text in ("Lanzar un experimento", 'href="/new"', "Tres controladores", "Tres pistas", "Cómo funciona",
                 "/static/media/cascade.mp4", "animateMotion", 'id="theme-toggle"', 'aria-current="page"'):
        assert text in home
    for key in ("lqr", "mpc", "cascade"):
        assert f"/new?controller={key}" in home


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
    assert 'value="0.4"' in client.get("/new", params={"from": job_id}).text
    # old links to the form (/?from=<id>) are redirected to /new
    old = client.get("/", params={"from": job_id}, follow_redirects=False)
    assert old.status_code == 307 and old.headers["location"] == f"/new?from={job_id}"
    assert f"/new?from={job_id}" in client.get(f"/experiments/{job_id}").text     # "Repetir" button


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
    assert 'value="circle" checked' in client.get("/new", params={"from": job_id}).text
    bad = client.post("/experiments", data={"controller": "cascade", "scenario": "nominal", "shape": "circle",
                                             "track.radius": "0.05", "time": "2", "seed": "0"})
    assert "No se pudo lanzar" in bad.text and "≥ 0.15" in bad.text


# ------------------------------------------------------------------ video and MuJoCo viewer
_RENDER = []


def _can_render():
    """Checked once: after a failed attempt, a second one can abort the process (GLFW)."""
    if not _RENDER:
        _RENDER.append(_try_render())
    return _RENDER[0]


def _try_render():
    try:
        import mujoco
        from src.components.vehicle.mujoco_car import MODEL_PATH
        mujoco.Renderer(mujoco.MjModel.from_xml_path(MODEL_PATH), 64, 64).close()
        import imageio_ffmpeg  # noqa: F401
        return True
    except Exception:
        return False


def test_video_time_limit(client):
    r = client.post("/api/experiments", json={"time": 90, "video": True})
    assert r.status_code == 422 and "video" in r.text


def test_video_failure_keeps_experiment(client, monkeypatch):
    import src.components.visualization.recorder as recorder

    def broken(*args, **kwargs):
        raise RuntimeError("no OpenGL here")
    monkeypatch.setattr(recorder, "GifRecorder", broken)
    job_id = client.post("/api/experiments", json={"time": 2, "video": True}).json()["id"]
    s = _wait(client, job_id)
    assert s["state"] == "done" and "no OpenGL" in s["video_error"]
    assert client.get(f"/api/experiments/{job_id}/files/recorrido.mp4").status_code == 404
    assert "No se pudo grabar el video" in client.get(f"/experiments/{job_id}").text


@pytest.mark.skipif(not _can_render(), reason="no off-screen OpenGL on this machine")
def test_video_is_recorded(client):
    job_id = client.post("/api/experiments", json={"time": 2, "video": True}).json()["id"]
    assert _wait(client, job_id)["state"] == "done"
    r = client.get(f"/api/experiments/{job_id}/files/recorrido.mp4")
    assert r.status_code == 200 and r.headers["content-type"] == "video/mp4" and len(r.content) > 1000
    assert "<video" in client.get(f"/experiments/{job_id}").text


def test_viewer_only_from_same_computer(client, monkeypatch):
    from app import viewer
    job_id = client.post("/api/experiments", json={"time": 1}).json()["id"]
    assert _wait(client, job_id)["state"] == "done"
    # the test client is not 127.0.0.1: the viewer is refused and its button is not shown
    assert client.post(f"/api/experiments/{job_id}/viewer").status_code == 403
    assert "Abrir en el visor de MuJoCo" not in client.get(f"/experiments/{job_id}").text
    # from the same computer: run.py is started with the saved configuration
    calls = []
    monkeypatch.setattr(viewer, "available", lambda request: True)
    monkeypatch.setattr(viewer.subprocess, "Popen", lambda cmd, **kw: calls.append(cmd) or type("P", (), {"pid": 1})())
    assert "Abrir en el visor de MuJoCo" in client.get(f"/experiments/{job_id}").text
    assert client.post(f"/api/experiments/{job_id}/viewer").json()["opened"]
    assert "Se abrió la ventana" in client.post(f"/experiments/{job_id}/viewer").text
    assert calls[0][1].endswith("run.py") and calls[0][2].endswith("config.yaml") and "--headless" not in calls[0]


def test_video_falls_back_to_gif_without_ffmpeg(client, monkeypatch):
    from app import worker
    monkeypatch.setattr(worker, "_has_ffmpeg", lambda: False)
    if not _can_render():
        pytest.skip("no off-screen OpenGL on this machine")
    job_id = client.post("/api/experiments", json={"time": 1, "video": True}).json()["id"]
    s = _wait(client, job_id)
    assert s["state"] == "done" and s["video_format"] == "gif"
    assert client.get(f"/api/experiments/{job_id}/files/recorrido.gif").headers["content-type"] == "image/gif"
    page = client.get(f"/experiments/{job_id}").text
    assert "recorrido.gif" in page and "imageio-ffmpeg" in page


def test_lqr_digital_twin_is_explained(client):
    fields = client.get("/form-fields", params={"controller": "lqr", "scenario": "digital_twin"}).text
    assert "se vuelve inestable en el gemelo digital" in fields
    assert "se vuelve inestable" not in client.get("/form-fields", params={"controller": "lqr"}).text
    job_id = client.post("/api/experiments", json={"controller": "lqr", "scenario": "digital_twin", "time": 8,
                                                   "seed": 0, "params": {"max_torque": 0.08,
                                                                         "v_target": 0.5}}).json()["id"]
    assert _wait(client, job_id)["state"] == "done"
    page = client.get(f"/experiments/{job_id}").text
    assert "En este experimento" in page and "cuaderno 05" in page


def test_lqr_digital_twin_recommended_setting(client):
    # the platform uses the tuned setting by default for the LQR in the digital twin
    fields = client.get("/form-fields", params={"controller": "lqr", "scenario": "digital_twin"}).text
    assert "Ajuste aplicado" in fields and 'value="0.01"' in fields
    cfg = client.get("/api/controllers").json()["lqr"]["digital_twin"]["params"]
    assert cfg["max_torque"] == 0.01 and cfg["v_target"] == 0.45
    applied = client.get("/form-fields", params={"controller": "lqr", "scenario": "digital_twin",
                                                 "preset": "lqr_twin"}).text
    assert 'name="params.max_torque"' in applied and 'value="0.01"' in applied and 'value="0.45"' in applied
    assert "Ajuste aplicado" in applied


# ------------------------------------------------------------------ deleting experiments
@pytest.fixture
def fresh(tmp_path):
    """Own results folder: these tests delete everything in it."""
    jobs = JobManager(results_dir=str(tmp_path), workers=1, executor="thread")
    with TestClient(create_app(jobs)) as c:
        yield c, jobs


def _launch(c, label):
    r = c.post("/api/experiments", json={"controller": "mpc", "time": 1, "label": label})
    job_id = r.json()["id"]
    assert _wait(c, job_id)["state"] == "done"
    return job_id


def test_delete_from_api(fresh):
    c, jobs = fresh
    a, b, d = (_launch(c, x) for x in "abd")
    before = c.get("/api/storage").json()
    assert before["experiments"] == 3 and before["bytes"] > 0
    r = c.delete(f"/api/experiments/{a}")
    assert r.status_code == 200 and r.json()["freed_bytes"] > 0
    assert c.get(f"/api/experiments/{a}").status_code == 404
    assert c.delete(f"/api/experiments/{a}").status_code == 404
    assert c.delete("/api/experiments/..%2F..").status_code == 404
    r = c.delete("/api/experiments").json()
    assert r["deleted"] == 2 and r["skipped"] == 0 and not r["failed"]
    assert c.get("/api/storage").json() == {"experiments": 0, "bytes": 0}


def test_active_experiment_is_not_deleted(fresh, monkeypatch):
    c, jobs = fresh
    job_id = _launch(c, "x")
    real = jobs.get

    def running(i):
        return {**real(i), "state": "running"}
    monkeypatch.setattr(jobs, "get", running)
    monkeypatch.setattr(jobs, "list", lambda: [running(job_id)])
    assert c.delete(f"/api/experiments/{job_id}").status_code == 409
    assert c.delete("/api/experiments").json() == {"deleted": 0, "skipped": 1, "failed": [], "freed_bytes": 0}
    assert "No se puede eliminar un experimento" in c.post(f"/experiments/{job_id}/delete?row=1").text
    page = c.get("/experiments").text
    assert "disabled" in page and "mientras está en cola" in page


def test_delete_from_pages(fresh):
    c, jobs = fresh
    a, b = _launch(c, "uno"), _launch(c, "dos")
    page = c.get("/experiments").text
    assert "Eliminar todo el historial" in page and f'hx-post="/experiments/{a}/delete?row=1"' in page
    assert "2 experimentos ·" in page and "en disco" in page
    assert f'hx-post="/experiments/{b}/delete"' in c.get(f"/experiments/{b}").text   # result page
    # one row (htmx): the row is removed and the counter updated out of band
    r = c.post(f"/experiments/{a}/delete?row=1", headers={"HX-Request": "true"})
    assert r.status_code == 200 and 'id="usage"' in r.text and "1 experimento ·" in r.text
    # from the result page: back to the history with a message
    r = c.post(f"/experiments/{b}/delete", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/experiments?deleted=1")
    assert "Se eliminó 1 experimento" in c.get(r.headers["location"]).text
    # everything
    _launch(c, "tres")
    r = c.post("/experiments/delete-all", headers={"HX-Request": "true"})
    assert r.headers["HX-Redirect"].startswith("/experiments?deleted=1")
    assert "Todavía no hay experimentos" in c.get("/experiments").text


def test_delete_can_be_disabled(fresh, monkeypatch):
    from app import settings
    c, jobs = fresh
    job_id = _launch(c, "x")
    monkeypatch.setattr(settings, "ALLOW_DELETE", False)
    assert c.delete(f"/api/experiments/{job_id}").status_code == 403
    assert c.delete("/api/experiments").status_code == 403
    assert c.post("/experiments/delete-all").status_code == 403
    assert "Eliminar" not in c.get("/experiments").text
    assert c.get(f"/api/experiments/{job_id}").status_code == 200
