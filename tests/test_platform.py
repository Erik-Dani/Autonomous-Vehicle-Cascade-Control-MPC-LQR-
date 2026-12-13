"""Tests of the platform features: ownership, filters, comparison, batches, English,
security headers and error pages."""

import ast
import os
import time

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("fasthtml")

from fastapi.testclient import TestClient  # noqa: E402

from app import help as help_es  # noqa: E402
from app import help_en, settings, stats  # noqa: E402
from app.i18n_en import EN  # noqa: E402
from app.jobs import JobManager  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def platform(tmp_path):
    jobs = JobManager(results_dir=str(tmp_path), workers=1, executor="thread")
    app = create_app(jobs)
    with TestClient(app) as a, TestClient(app) as b:
        yield a, b, jobs


def _wait(client, job_id, timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        s = client.get(f"/api/experiments/{job_id}").json()
        if s["state"] in ("done", "error"):
            return s
        time.sleep(0.2)
    raise TimeoutError(job_id)


def _launch(c, label, **kw):
    r = c.post("/api/experiments", json={"controller": "mpc", "time": 1, "label": label, **kw})
    assert r.status_code == 202, r.text
    assert _wait(c, r.json()["id"])["state"] == "done"
    return r.json()


# ------------------------------------------------------------------ ownership
def test_only_the_owner_deletes(platform, monkeypatch):
    alice, bob, jobs = platform
    a = _launch(alice, "de alice")
    assert a["mine"] and len(a["owner_token"]) == 32 and "owner" not in a
    assert alice.get(f"/api/experiments/{a['id']}").json()["mine"] is True
    assert bob.get(f"/api/experiments/{a['id']}").json()["mine"] is False
    # bob cannot delete it, neither one by one nor with "delete all"
    assert bob.delete(f"/api/experiments/{a['id']}").status_code == 403
    assert bob.delete("/api/experiments").json()["deleted"] == 0
    assert bob.post(f"/experiments/{a['id']}/delete").status_code == 403
    page = bob.get("/experiments").text
    assert f'/experiments/{a["id"]}/delete' not in page and "Eliminar mis experimentos" not in page
    # a program without cookies uses the owner token
    with TestClient(alice.app) as script:
        assert script.delete(f"/api/experiments/{a['id']}").status_code == 403
        script.cookies.clear()
        assert script.delete(f"/api/experiments/{a['id']}",
                             headers={"X-Owner-Token": a["owner_token"]}).status_code == 200
    # the administrator token deletes anything
    b = _launch(alice, "otro")
    monkeypatch.setattr(settings, "ADMIN_TOKEN", "secreto-de-prueba")
    assert bob.delete(f"/api/experiments/{b['id']}", headers={"X-Admin-Token": "otro"}).status_code == 403
    assert bob.delete(f"/api/experiments/{b['id']}", headers={"X-Admin-Token": "secreto-de-prueba"}).status_code == 200


def test_local_computer_is_administrator(tmp_path):
    from app import web
    web.set_context(owner_token="", admin=True)
    assert web.owns({"owner": "abc"}) and web.owns({})
    web.set_context(owner_token="f" * 32, admin=False)
    assert not web.owns({}) and web.owns({"owner": web.owner_hash("f" * 32)})


# ------------------------------------------------------------------ filters
def test_filters(platform):
    alice, bob, jobs = platform
    _launch(alice, "uno mpc")
    _launch(bob, "dos lqr", controller="lqr")
    assert [e["label"] for e in alice.get("/api/experiments", params={"controller": "lqr"}).json()] == ["dos lqr"]
    assert [e["label"] for e in alice.get("/api/experiments", params={"mine": True}).json()] == ["uno mpc"]
    assert [e["label"] for e in alice.get("/api/experiments", params={"q": "UNO"}).json()] == ["uno mpc"]
    assert alice.get("/api/experiments", params={"state": "error"}).json() == []
    assert alice.get("/api/experiments", params={"controller": "pid"}).status_code == 422
    page = alice.get("/experiments", params={"controller": "lqr"}).text
    assert "dos lqr" in page and "uno mpc" not in page and "1 experimento mostrado de 2" in page
    assert "Quitar filtros" in page
    assert "Ningún experimento coincide" in alice.get("/experiments", params={"q": "zzz"}).text


# ------------------------------------------------------------------ comparison
def test_compare(platform):
    alice, bob, jobs = platform
    a = _launch(alice, "base")["id"]
    b = _launch(alice, "horizonte 8", params={"horizon": 8})["id"]
    r = alice.get("/api/compare", params={"ids": f"{a},{b}"}).json()
    assert [e["id"] for e in r["experiments"]] == [a, b] and len(r["valid"]) == 2
    svg = alice.get("/api/compare/plot.svg", params={"ids": f"{a},{b}"})
    assert svg.status_code == 200 and svg.headers["content-type"].startswith("image/svg") and b"<svg" in svg.content
    assert alice.get("/api/compare", params={"ids": a}).status_code == 422
    assert alice.get("/api/compare", params={"ids": f"{a},zzz"}).status_code == 404
    page = alice.get(f"/compare?ids={a}&ids={b}").text            # repeated ids, as the history form sends them
    assert "Tabla comparativa" in page and "horizonte 8" in page and "params.horizon" in page
    assert "/api/compare/plot.svg" in page
    assert "Elija al menos dos" in alice.get(f"/compare?ids={a}").text
    assert 'name="ids"' in alice.get("/experiments").text and "Comparar seleccionados" in alice.get("/experiments").text


# ------------------------------------------------------------------ batches
def test_batch(platform):
    alice, bob, jobs = platform
    r = alice.post("/api/batches", json={"controller": "mpc", "scenario": "digital_twin", "time": 1, "seed": 4,
                                         "runs": 3, "label": "lote"})
    assert r.status_code == 202, r.text
    batch = r.json()
    assert batch["seeds"] == [4, 5, 6] and len(batch["owner_token"]) == 32
    for run in batch["runs"]:
        _wait(alice, run["id"])
    got = alice.get(f"/api/batches/{batch['id']}").json()
    st = got["statistics"]
    assert st["runs"] == 3 and st["done"] == 3 and st["active"] == 0
    assert st["valid"] + len(st["seeds_invalid"]) == 3
    if st["valid"]:
        assert st["metrics"]["rms_cm"]["n"] == st["valid"]
    page = alice.get(f"/batches/{batch['id']}").text
    assert "Corridas válidas" in page and "Semilla 4" in page and "Semilla 6" in page
    assert alice.get("/api/batches/zzz").status_code == 404
    assert alice.get("/batches/zzz").status_code == 404
    assert alice.post("/api/batches", json={"runs": settings.MAX_BATCH + 1}).status_code == 422
    assert alice.post("/api/batches", json={"runs": 2, "video": True, "time": 5}).status_code == 422
    # from the form: repetitions > 1 opens the batch page
    form = {"controller": "mpc", "scenario": "digital_twin", "shape": "figure_eight", "time": "1", "seed": "0",
            "runs": "2"}
    r = alice.post("/experiments", data=form, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/batches/")
    assert "un lote de varias semillas no graba video" in alice.post("/experiments", data={**form, "video": "on"}).text


def test_batch_statistics():
    ok = {"lost_track_at_s": None, "unstable_at_s": None, "max_abs_error_cm": 5.0, "rms_cm": 2.0}
    lost = {**ok, "lost_track_at_s": 3.0}
    runs = [{"state": "done", "seed": 0, "summary": ok}, {"state": "done", "seed": 1, "summary": {**ok, "rms_cm": 4.0}},
            {"state": "done", "seed": 2, "summary": lost}, {"state": "running", "seed": 3}]
    st = stats.batch_summary(runs)
    assert (st["valid"], st["done"], st["active"], st["seeds_invalid"]) == (2, 3, 1, [2])
    m = st["metrics"]["rms_cm"]
    assert m["mean"] == pytest.approx(3.0) and m["std"] == pytest.approx(2 ** 0.5) and m["n"] == 2
    assert not stats.is_valid({**ok, "max_abs_error_cm": 31})


# ------------------------------------------------------------------ English
def test_english_pages(platform):
    alice, bob, jobs = platform
    a = _launch(alice, "run")["id"]
    home = alice.get("/", params={"lang": "en"})
    assert '<html lang="en"' in home.text and "Launch an experiment" in home.text
    assert "lang=en" in home.headers.get("set-cookie", "")
    for path in ("/new", "/experiments", f"/experiments/{a}", "/help", "/help?controller=lqr",
                 f"/compare?ids={a},{a}"):
        page = alice.get(path).text                            # the cookie keeps the language
        assert '<html lang="en"' in page, path
        for spanish in ("Nuevo experimento", "Historial de experimentos", "Simulación en MuJoCo",
                        "Parámetros del controlador", "Si se aumenta", "Lanzar experimento"):
            assert spanish not in page, (path, spanish)
    plot = alice.get(f"/api/experiments/{a}/files/plot.svg", params={"lang": "en"}).text
    assert "Trajectory" in plot and "Trayectoria" not in plot
    assert '<html lang="es"' in alice.get("/", params={"lang": "es"}).text


def test_every_text_is_translated():
    """Every _("...") of app/ui.py has an English version, and both help files have the same entries."""
    tree = ast.parse(open(os.path.join("app", "ui.py"), encoding="utf-8").read())
    texts = {n.args[0].value for n in ast.walk(tree)
             if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_"
             and n.args and isinstance(n.args[0], ast.Constant)}
    from app import ui
    for d in (ui.CONTROLLERS, ui.SCENARIOS, ui.SHAPES, ui.STATES, ui.KIND):
        texts |= set(d.values())
    for spec in list(ui.FIELDS.values()) + list(ui.TRACK_FIELDS.values()) + [ui.TWIN_FIELDS]:
        texts |= {label for _, label in spec}
    texts |= {label for _, label, _ in ui.SUMMARY}
    assert sorted(texts - set(EN)) == []
    for name in ("CONTROLLER_INFO", "SCENARIO_INFO", "PARAMS", "SHAPES", "TRACK", "TWIN", "LQR_TWIN_PRESET"):
        es, en = getattr(help_es, name), getattr(help_en, name)
        assert set(es) == set(en), name
        if name == "PARAMS":
            for c in es:
                assert set(es[c]) == set(en[c])
    for name in ("GENERAL", "RESULTS", "TOOLS", "TIPS", "COMPARE_BATCH"):
        assert len(getattr(help_es, name)) == len(getattr(help_en, name)), name
    assert [k for k, _ in help_es.RESULTS] == [k for k, _ in help_en.RESULTS]


# ------------------------------------------------------------------ security and errors
def test_security_headers_and_cross_site(platform):
    alice, bob, jobs = platform
    r = alice.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"
    assert "HttpOnly" in r.headers.get("set-cookie", "") or "owner=" in str(alice.cookies)
    a = _launch(alice, "x")["id"]
    # a page of another site cannot delete or launch anything
    evil = {"Origin": "https://evil.example", "Sec-Fetch-Site": "cross-site"}
    assert alice.post("/experiments/delete-all", headers=evil).status_code == 403
    assert alice.post(f"/experiments/{a}/delete", headers={"Origin": "https://evil.example"}).status_code == 403
    assert alice.post("/api/experiments", json={}, headers=evil).status_code == 403
    assert alice.get(f"/api/experiments/{a}").status_code == 200
    # the same site still works
    assert alice.post(f"/experiments/{a}/delete", headers={"Origin": "http://testserver",
                                                           "Sec-Fetch-Site": "same-origin"},
                      follow_redirects=False).status_code == 303


def test_error_pages_and_offline_docs(platform):
    alice, bob, jobs = platform
    r = alice.get("/no-existe")
    assert r.status_code == 404 and "Página no encontrada" in r.text and '<html lang="es"' in r.text
    r = alice.get("/experiments/abc123")
    assert r.status_code == 404 and "Experimento no encontrado" in r.text
    docs = alice.get("/docs").text
    assert "cdn.jsdelivr.net" not in docs and "/static/swagger/swagger-ui-bundle.js" in docs
    for f in ("swagger-ui-bundle.js", "swagger-ui.css", "init.js"):
        assert alice.get(f"/static/swagger/{f}").status_code == 200
    assert alice.get("/redoc").status_code == 404
