"""
JSON API (FastAPI) under ``/api``. Interactive documentation at ``/docs``.

    GET    /api/health                         server state
    GET    /api/controllers                    defaults of every controller and scenario
    POST   /api/experiments                    queue an experiment          -> 202 + status
    GET    /api/experiments                    list of experiments
    GET    /api/experiments/{id}               state, progress and summary
    GET    /api/experiments/{id}/files/{name}  timeseries.csv | summary.json | config.yaml | plot.svg
                                               | recorrido.mp4 (only if requested with "video": true)
    POST   /api/experiments/{id}/viewer        open the MuJoCo viewer (only from the same computer)
    DELETE /api/experiments/{id}               delete one of your experiments
    DELETE /api/experiments                    delete all your finished experiments
    GET    /api/storage                        experiments stored and disk space
    POST   /api/batches                        the same experiment with N seeds  -> 202
    GET    /api/batches/{id}                   runs of a batch and their statistics
    GET    /api/compare?ids=a,b,...            summaries of 2 to 6 experiments side by side
    GET    /api/compare/plot.svg?ids=a,b,...   the same experiments in one figure

Ownership: whoever creates an experiment owns it. Browsers are recognized by an
anonymous cookie; programs receive ``owner_token`` when they create an experiment
or a batch and send it in the ``X-Owner-Token`` header to delete it later. The
computer that runs the server (or a request with ``X-Admin-Token``) may delete any
experiment.
"""

import os
import tempfile

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, Response

from app import settings, stats, web
from app import limits, viewer
from app.jobs import QueueFull
from app.plots import comparison_figure, figure_from_files
from app.schemas import BatchRequest, ExperimentRequest
from src.api import CONTROLLERS, load_config

router = APIRouter(prefix="/api", tags=["experiments"])


def jobs(request: Request):
    return request.app.state.jobs


def public(status):
    """Status as shown to clients: the owner hash is replaced by ``mine``."""
    out = {k: v for k, v in status.items() if k not in ("owner", "traceback")}
    out["mine"] = web.owns(status) if status.get("owner") else False
    return out


def _links(job_id):
    base = f"/api/experiments/{job_id}"
    return {"self": base, "page": f"/experiments/{job_id}",
            "files": {name: f"{base}/files/{name}" for name in settings.FILES}}


@router.get("/health")
def health(request: Request):
    active = [s for s in jobs(request).list() if s["state"] in ("queued", "running")]
    return {"ok": True, "version": settings.VERSION, "workers": settings.WORKERS,
            "active_experiments": len(active), "max_queue": settings.MAX_QUEUE,
            "max_time_s": settings.MAX_TIME}


@router.get("/controllers")
def controllers():
    """Configuration used by every (controller, scenario); any ``params`` or
    ``uncertainty`` key shown here can be changed in ``POST /api/experiments``.
    ``limits`` gives the allowed range of each one (``tested``: minimum found by
    simulation; ``physical``: limit of the car or of the mathematics)."""
    out = {}
    for c in CONTROLLERS:
        out[c] = {}
        for scenario in settings.SCENARIOS:
            cfg = load_config(settings.config_file(c, scenario))
            out[c][scenario] = {k: cfg[k] for k in ("track", "params", "uncertainty")}
        out[c]["limits"] = {path: {"min": lo, "max": hi, "kind": kind}
                            for path, (lo, hi, kind) in {**limits.PARAMS[c], **limits.TWIN, **limits.TRACK}.items()}
    return out


@router.post("/experiments", status_code=202)
def create_experiment(body: ExperimentRequest, request: Request):
    """Queue an experiment. The answer includes ``owner_token``: keep it to delete the
    experiment later from a program (header ``X-Owner-Token``)."""
    try:
        status = jobs(request).submit(body, owner=web.owner_hash(web.owner()))
    except (ValueError, KeyError) as exc:
        raise HTTPException(422, str(exc).strip("'\""))
    except QueueFull as exc:
        raise HTTPException(503, str(exc))
    return {**public(status), "owner_token": web.owner(), "links": _links(status["id"])}


LIST_KEYS = ("id", "state", "controller", "scenario", "shape", "time", "seed", "label", "created",
             "duration_s", "batch")


@router.get("/experiments")
def list_experiments(request: Request, limit: int = 50,
                     controller: Optional[Literal["lqr", "mpc", "cascade"]] = None,
                     scenario: Optional[Literal["nominal", "digital_twin"]] = None,
                     shape: Optional[Literal["figure_eight", "circle", "wavy_oval"]] = None,
                     state: Optional[Literal["queued", "running", "done", "error"]] = None,
                     q: Optional[str] = Query(None, max_length=80, description="text in the label or id"),
                     mine: bool = False, batch: Optional[str] = None):
    """Experiments, newest first, optionally filtered."""
    found = jobs(request).search(controller, scenario, shape, state, q,
                                 owner=web.owner_hash(web.owner()) if mine else None, batch=batch)
    return [{**{k: s.get(k) for k in LIST_KEYS}, "mine": public(s)["mine"]}
            for s in found[:max(1, min(limit, 500))]]


@router.get("/experiments/{job_id}")
def get_experiment(job_id: str, request: Request):
    try:
        status = jobs(request).get(job_id)
    except KeyError:
        raise HTTPException(404, "experiment not found")
    return {**public(status), "links": _links(job_id)}


def _check_delete_allowed():
    if not settings.ALLOW_DELETE:
        raise HTTPException(403, "deleting experiments is disabled on this server (PLATFORM_ALLOW_DELETE=0)")


@router.delete("/experiments/{job_id}")
def delete_experiment(job_id: str, request: Request):
    """Delete one of your finished experiments and its files."""
    _check_delete_allowed()
    try:
        status = jobs(request).get(job_id)
    except KeyError:
        raise HTTPException(404, "experiment not found")
    if not web.owns(status):
        raise HTTPException(403, "only whoever launched this experiment can delete it")
    try:
        freed = jobs(request).delete(job_id)
    except KeyError:
        raise HTTPException(404, "experiment not found")
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except OSError as exc:
        raise HTTPException(500, f"could not delete every file (is one open in another program?): {exc}")
    return {"deleted": job_id, "freed_bytes": freed}


@router.delete("/experiments")
def delete_all_experiments(request: Request):
    """Delete all your finished experiments (every one from the server's own computer);
    queued and running ones are kept."""
    _check_delete_allowed()
    return jobs(request).delete_all(allowed=web.owns)


@router.get("/storage")
def storage(request: Request):
    """How many experiments are stored and how much disk space they take."""
    return jobs(request).usage()


@router.get("/experiments/{job_id}/files/{name}")
def get_file(job_id: str, name: str, request: Request, lang: Optional[Literal["es", "en"]] = None):
    """A file of a finished experiment. For ``plot.svg``, ``lang=en`` gives the figure in English."""
    try:
        path = jobs(request).file(job_id, name)
    except KeyError:
        raise HTTPException(404, "file not found (unknown name or experiment not finished)")
    if name == "plot.svg" and (lang or web.lang()) != "es":
        path = figure_from_files(os.path.dirname(path), lang or web.lang())
    return FileResponse(path, media_type=settings.FILES[name],
                        filename=None if name == "plot.svg" else f"{job_id}_{name}")


@router.post("/experiments/{job_id}/viewer")
def open_viewer(job_id: str, request: Request):
    """Replay the experiment in the interactive MuJoCo viewer, on the computer that runs the server.

    Allowed only for requests from that same computer and when ``PLATFORM_VIEWER=1``.
    """
    if not viewer.available(request):
        raise HTTPException(403, "the MuJoCo viewer can only be opened from the computer that runs the server")
    try:
        status = jobs(request).get(job_id)
    except KeyError:
        raise HTTPException(404, "experiment not found")
    if status["state"] != "done":
        raise HTTPException(409, "the experiment has not finished yet")
    pid = viewer.open_viewer(jobs(request)._dir(job_id))
    return {"opened": True, "pid": pid, "duration_s": status["time"]}


# ------------------------------------------------------------------ batches
def batch_view(runs):
    first = runs[0]
    return {"id": first["batch"], "controller": first["controller"], "scenario": first["scenario"],
            "shape": first.get("shape"), "time": first["time"], "label": first.get("label"),
            "seeds": [r["seed"] for r in runs], "runs": [public(r) for r in runs],
            "statistics": stats.batch_summary(runs),
            "valid_criterion": f"did not leave the course, stable, max lateral error <= "
                               f"{stats.VALID_MAX_ERROR_CM:g} cm"}


@router.post("/batches", status_code=202)
def create_batch(body: BatchRequest, request: Request):
    """Queue the same experiment ``runs`` times with seeds ``seed``, ``seed + 1``, ...
    (the seed only matters in the digital twin)."""
    try:
        batch, runs = jobs(request).submit_batch(body.single(), body.runs,
                                                 owner=web.owner_hash(web.owner()))
    except (ValueError, KeyError) as exc:
        raise HTTPException(422, str(exc).strip("'\""))
    except QueueFull as exc:
        raise HTTPException(503, str(exc))
    return {**batch_view(runs), "owner_token": web.owner(),
            "links": {"self": f"/api/batches/{batch}", "page": f"/batches/{batch}"}}


@router.get("/batches/{batch_id}")
def get_batch(batch_id: str, request: Request):
    """Runs of a batch and statistics over its valid runs (mean, standard deviation, min, max)."""
    try:
        return batch_view(jobs(request).batch(batch_id))
    except KeyError:
        raise HTTPException(404, "batch not found")


# ------------------------------------------------------------------ comparison
def compare_ids(ids):
    found = [i for i in dict.fromkeys(x.strip() for x in (ids or "").split(",")) if i]
    if not 2 <= len(found) <= settings.MAX_COMPARE:
        raise HTTPException(422, f"give between 2 and {settings.MAX_COMPARE} experiment ids separated by commas")
    return found


def finished(request, ids):
    out = []
    for job_id in ids:
        try:
            s = jobs(request).get(job_id)
        except KeyError:
            raise HTTPException(404, f"experiment {job_id} not found")
        if s["state"] != "done":
            raise HTTPException(409, f"experiment {job_id} has not finished")
        out.append(s)
    return out


@router.get("/compare")
def compare(request: Request, ids: str = Query(..., description="2 to 6 ids separated by commas")):
    """Summaries of several finished experiments side by side, in the given order."""
    runs = finished(request, compare_ids(ids))
    keys = ("id", "label", "controller", "scenario", "shape", "time", "seed", "summary")
    return {"experiments": [{k: s.get(k) for k in keys} for s in runs],
            "valid": [stats.is_valid(s.get("summary")) for s in runs],
            "links": {"plot": f"/api/compare/plot.svg?ids={','.join(s['id'] for s in runs)}",
                      "page": f"/compare?ids={','.join(s['id'] for s in runs)}"}}


@router.get("/compare/plot.svg")
def compare_plot(request: Request, ids: str = Query(...), lang: Optional[Literal["es", "en"]] = None):
    """Trajectories, lateral error and speed of the experiments in one figure (SVG)."""
    runs = finished(request, compare_ids(ids))
    names = {"es": {"lqr": "LQR", "mpc": "MPC", "cascade": "Cascada"},
             "en": {"lqr": "LQR", "mpc": "MPC", "cascade": "Cascade"}}[lang or web.lang()]
    items = [(jobs(request)._dir(s["id"]), s.get("label") or f"{names[s['controller']]} · {s['id']}")
             for s in runs]
    with tempfile.TemporaryDirectory() as tmp:
        path = comparison_figure(items, os.path.join(tmp, "compare.svg"), lang or web.lang())
        with open(path, "rb") as f:
            svg = f.read()
    return Response(svg, media_type="image/svg+xml")
