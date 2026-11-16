"""
Code that runs inside a worker process: one experiment from start to end.

The state of the experiment is written to ``status.json`` in its folder, so the
web server (another process) only has to read that file to know how it is going.
"""

import json
import math
import os
import time
import traceback

STATUS = "status.json"


def write_status(job_dir, **fields):
    """Update ``status.json`` (atomic write: the reader never sees half a file)."""
    path = os.path.join(job_dir, STATUS)
    try:
        with open(path, encoding="utf-8") as f:
            status = json.load(f)
    except (OSError, ValueError):
        status = {}
    status.update(fields)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(status, f, indent=2)
    os.replace(tmp, path)
    return status


def _finite(d):
    """NaN/inf are not valid JSON: replace them by None."""
    return {k: (None if isinstance(v, float) and not math.isfinite(v) else v) for k, v in d.items()}


def run_experiment(job_dir, cfg, video=False):
    """Simulate ``cfg`` and leave ``timeseries.csv``, ``summary.json``, ``config.yaml`` and ``plot.svg``.

    With ``video`` the MuJoCo scene is also recorded in real time to ``recorrido.mp4``.
    If the video cannot be made (no OpenGL, missing ffmpeg...), the experiment is
    repeated without it and ``video_error`` explains why.
    """
    os.environ.setdefault("MPLBACKEND", "Agg")
    from src.api import save_results, simulate, summarize
    from app.plots import experiment_figure

    t0 = time.time()
    write_status(job_dir, state="running", started=t0, progress=0.0)
    last = [0.0]

    def progress(frac):
        if frac - last[0] >= 0.02 or frac >= 1.0:      # at most ~50 writes per run
            last[0] = frac
            write_status(job_dir, progress=round(frac, 3))

    try:
        res = None
        if video:
            try:
                res = simulate(cfg, progress=progress, gif=os.path.join(job_dir, "recorrido.mp4"),
                               video_speedup=1.0)
            except Exception as exc:                   # keep the experiment, drop the video
                partial = os.path.join(job_dir, "recorrido.mp4")
                if os.path.exists(partial):
                    os.remove(partial)
                write_status(job_dir, video_error=f"{type(exc).__name__}: {exc}", progress=0.0)
                last[0] = 0.0
        if res is None:
            res = simulate(cfg, progress=progress)
        save_results(res, job_dir)
        experiment_figure(res, os.path.join(job_dir, "plot.svg"))
        write_status(job_dir, state="done", progress=1.0, finished=time.time(),
                     duration_s=round(time.time() - t0, 2), summary=_finite(summarize(res)))
    except Exception as exc:                           # the error is shown to the user
        write_status(job_dir, state="error", finished=time.time(),
                     error=f"{type(exc).__name__}: {exc}",
                     traceback=traceback.format_exc(limit=5))
