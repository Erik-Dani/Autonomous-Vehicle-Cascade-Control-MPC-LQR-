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
    status = {}
    for attempt in range(100):
        try:
            with open(path, encoding="utf-8") as f:
                status = json.load(f)
            break
        except FileNotFoundError:
            break
        except (PermissionError, ValueError):   # being replaced right now (Windows): retry
            time.sleep(0.02)
    status.update(fields)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(status, f, indent=2)
    for attempt in range(100):       # Windows refuses the swap while the server is reading the file
        try:
            os.replace(tmp, path)
            break
        except PermissionError:
            if attempt == 99:
                raise
            time.sleep(0.02)
    return status


def _finite(d):
    """NaN/inf are not valid JSON: replace them by None."""
    return {k: (None if isinstance(v, float) and not math.isfinite(v) else v) for k, v in d.items()}


def _has_ffmpeg():
    """True if MP4 videos can be written (imageio + imageio-ffmpeg installed)."""
    import importlib.util
    return all(importlib.util.find_spec(m) is not None for m in ("imageio", "imageio_ffmpeg"))


def run_experiment(job_dir, cfg, video=False):
    """Simulate ``cfg`` and leave ``timeseries.csv``, ``summary.json``, ``config.yaml`` and ``plot.svg``.

    With ``video`` the MuJoCo scene is also recorded in real time to ``recorrido.mp4``
    or, if ``imageio-ffmpeg`` is not installed, to ``recorrido.gif``. If the video
    cannot be made at all (e.g. no OpenGL), the experiment is repeated without it
    and ``video_error`` explains why.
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
            formats = ["mp4", "gif"] if _has_ffmpeg() else ["gif"]
            errors = []
            for fmt in formats:                        # MP4 first; GIF if MP4 is not possible
                target = os.path.join(job_dir, f"recorrido.{fmt}")
                write_status(job_dir, video_format=fmt, progress=0.0)
                last[0] = 0.0
                try:
                    res = simulate(cfg, progress=progress, gif=target, video_speedup=1.0)
                    break
                except Exception as exc:               # keep the experiment, try the next format
                    errors.append(f"{fmt}: {type(exc).__name__}: {exc}")
                    try:
                        os.remove(target)
                    except OSError:
                        pass
            if res is None:
                write_status(job_dir, video_error=" | ".join(errors), video_format=None, progress=0.0)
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
