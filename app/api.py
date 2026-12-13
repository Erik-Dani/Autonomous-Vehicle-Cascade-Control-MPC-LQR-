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
"""

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from app import settings
from app import limits, viewer
from app.jobs import QueueFull
from app.schemas import ExperimentRequest
from src.api import CONTROLLERS, load_config

router = APIRouter(prefix="/api", tags=["experiments"])


def jobs(request: Request):
    return request.app.state.jobs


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
    try:
        status = jobs(request).submit(body)
    except (ValueError, KeyError) as exc:
        raise HTTPException(422, str(exc).strip("'\""))
    except QueueFull as exc:
        raise HTTPException(503, str(exc))
    return {**status, "links": _links(status["id"])}


@router.get("/experiments")
def list_experiments(request: Request, limit: int = 50):
    return [{k: s.get(k) for k in ("id", "state", "controller", "scenario", "time", "seed",
                                   "label", "created", "duration_s")}
            for s in jobs(request).list()[:max(1, min(limit, 500))]]


@router.get("/experiments/{job_id}")
def get_experiment(job_id: str, request: Request):
    try:
        status = jobs(request).get(job_id)
    except KeyError:
        raise HTTPException(404, "experiment not found")
    status.pop("traceback", None)
    return {**status, "links": _links(job_id)}


def _check_delete_allowed():
    if not settings.ALLOW_DELETE:
        raise HTTPException(403, "deleting experiments is disabled on this server (PLATFORM_ALLOW_DELETE=0)")


@router.delete("/experiments/{job_id}")
def delete_experiment(job_id: str, request: Request):
    """Delete one finished experiment and its files."""
    _check_delete_allowed()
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
    """Delete every finished experiment; queued and running ones are kept."""
    _check_delete_allowed()
    return jobs(request).delete_all()


@router.get("/storage")
def storage(request: Request):
    """How many experiments are stored and how much disk space they take."""
    return jobs(request).usage()


@router.get("/experiments/{job_id}/files/{name}")
def get_file(job_id: str, name: str, request: Request):
    try:
        path = jobs(request).file(job_id, name)
    except KeyError:
        raise HTTPException(404, "file not found (unknown name or experiment not finished)")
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
