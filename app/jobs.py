"""
Simple experiment queue.

* Each experiment gets a folder ``RESULTS_DIR/<id>/`` with ``request.json``
  (what was asked), ``status.json`` (state and progress) and, when it finishes,
  the same text files that ``run.py`` writes plus ``plot.svg``.
* Simulations run in a pool of worker processes (``PLATFORM_WORKERS`` at a
  time); the rest wait in the pool's queue in arrival order.
* The state lives on disk, so the list of experiments survives a restart of the
  server. Experiments that were queued or running when the server stopped are
  marked as interrupted.

This is deliberately minimal; it can be replaced by a real queue (Redis/RQ,
Celery...) without changing the API, because the API only uses ``JobManager``.
"""

import json
import multiprocessing as mp
import os
import shutil
import stat
import sys
import time
import uuid
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool

from app import settings
from app.worker import STATUS, run_experiment, write_status

ACTIVE = ("queued", "running")


def _folder_size(path):
    total = 0
    for root, _, files in os.walk(path):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
            except OSError:
                pass
    return total


def _remove_tree(path, attempts=5):
    """shutil.rmtree with retries: on Windows a file that the browser or an antivirus
    has open for a moment (e.g. the video) cannot be deleted until it is released."""
    def readonly(func, p, _exc):              # read-only files (Windows) cannot be removed otherwise
        os.chmod(p, stat.S_IWRITE)
        func(p)
    for i in range(attempts):
        try:
            shutil.rmtree(path, onerror=readonly) if sys.version_info < (3, 12) else \
                shutil.rmtree(path, onexc=readonly)
            return
        except FileNotFoundError:
            return
        except OSError:
            if i == attempts - 1:
                raise
            time.sleep(0.3 * (i + 1))


class QueueFull(Exception):
    pass


class JobManager:
    def __init__(self, results_dir=None, workers=None, executor=None):
        self.results_dir = results_dir or settings.RESULTS_DIR
        self.workers = workers or settings.WORKERS
        self.kind = executor or settings.EXECUTOR
        os.makedirs(self.results_dir, exist_ok=True)
        self._pool = None
        self._mark_interrupted()

    # --------------------------------------------------------------- pool
    @property
    def pool(self):
        if self._pool is None:
            if self.kind == "thread":
                self._pool = ThreadPoolExecutor(self.workers)
            else:   # "spawn": same behaviour on Windows and Linux, safe with the server threads
                self._pool = ProcessPoolExecutor(self.workers, mp_context=mp.get_context("spawn"))
        return self._pool

    def shutdown(self):
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)
            self._pool = None

    # --------------------------------------------------------------- jobs
    def _dir(self, job_id):
        if not job_id.isalnum():                 # ids are hex: avoids "../" tricks
            raise KeyError(job_id)
        return os.path.join(self.results_dir, job_id)

    def submit(self, request, owner="", batch=None, _checked=False):
        """Validate and queue an ``ExperimentRequest``; returns the status dict.
        ``owner`` is the hash of whoever launched it (see app/web.py); ``batch`` groups
        the runs of a batch of seeds."""
        cfg = request.build_config()             # ValueError/KeyError if invalid
        if not _checked and self.active() >= settings.MAX_QUEUE:
            raise QueueFull(f"there are already {settings.MAX_QUEUE} experiments waiting")
        job_id = uuid.uuid4().hex[:12]
        job_dir = self._dir(job_id)
        os.makedirs(job_dir)
        with open(os.path.join(job_dir, "request.json"), "w", encoding="utf-8") as f:
            json.dump(request.model_dump(), f, indent=2)
        status = write_status(job_dir, id=job_id, state="queued", created=time.time(),
                              progress=0.0, controller=request.controller,
                              scenario=request.scenario, time=request.time,
                              seed=request.seed, label=request.label,
                              shape=cfg["track"]["shape"], video=request.video,
                              owner=owner, batch=batch)
        try:
            future = self.pool.submit(run_experiment, job_dir, cfg, request.video)
        except BrokenProcessPool:                   # a previous worker died: start a new pool
            self._pool = None
            future = self.pool.submit(run_experiment, job_dir, cfg, request.video)
        future.add_done_callback(lambda f, d=job_dir: self._check_crash(f, d))
        return status

    def active(self):
        return sum(1 for s in self.list() if s["state"] in ACTIVE)

    def submit_batch(self, request, runs, owner=""):
        """Queue ``runs`` copies of ``request`` with consecutive seeds (request.seed, +1, ...).
        Returns (batch id, list of status dicts)."""
        if runs < 2:
            raise ValueError("a batch needs at least 2 runs")
        request.build_config()                   # validate once before queueing anything
        if self.active() + runs > settings.MAX_QUEUE:
            raise QueueFull(f"the queue admits {settings.MAX_QUEUE} experiments; "
                            f"{self.active()} are waiting or running")
        batch = uuid.uuid4().hex[:12]
        out = []
        for i in range(runs):
            r = request.model_copy(update={"seed": request.seed + i})
            out.append(self.submit(r, owner=owner, batch=batch, _checked=True))
        return batch, out

    def batch(self, batch_id):
        """Runs of a batch, by seed (KeyError if there is none)."""
        runs = sorted((s for s in self.list() if s.get("batch") == batch_id), key=lambda s: s.get("seed", 0))
        if not runs:
            raise KeyError(batch_id)
        return runs

    def search(self, controller=None, scenario=None, shape=None, state=None, text=None, owner=None,
               batch=None):
        """Experiments that match every given filter (newest first). ``text`` searches the
        label and the id; ``owner`` is an owner hash."""
        text = (text or "").strip().lower()
        out = []
        for s in self.list():
            if controller and s.get("controller") != controller:
                continue
            if scenario and s.get("scenario") != scenario:
                continue
            if shape and s.get("shape", "figure_eight") != shape:
                continue
            if state and s.get("state") != state:
                continue
            if owner is not None and s.get("owner") != owner:
                continue
            if batch and s.get("batch") != batch:
                continue
            if text and text not in (s.get("label") or "").lower() and text not in s["id"]:
                continue
            out.append(s)
        return out

    def get(self, job_id):
        """Status dict of an experiment (KeyError if it does not exist)."""
        path = os.path.join(self._dir(job_id), STATUS)
        if not os.path.exists(path):
            raise KeyError(job_id)
        for _ in range(5):                       # file replaced at that instant: retry
            try:
                with open(path, encoding="utf-8") as f:
                    status = json.load(f)
                break
            except (OSError, ValueError):
                time.sleep(0.05)
        else:
            raise KeyError(job_id)
        if status["state"] == "queued":
            ahead = [s for s in self.list() if s["state"] in ACTIVE and s["created"] < status["created"]]
            status["queue_position"] = max(0, len(ahead) - self.workers + 1)
        return status

    def list(self):
        """Every experiment, the newest first."""
        out = []
        for name in os.listdir(self.results_dir):
            path = os.path.join(self.results_dir, name, STATUS)
            try:
                with open(path, encoding="utf-8") as f:
                    out.append(json.load(f))
            except (OSError, ValueError):
                continue
        return sorted(out, key=lambda s: s.get("created", 0), reverse=True)

    def file(self, job_id, name):
        """Path of a result file (KeyError if not allowed or not there yet)."""
        if name not in settings.FILES:
            raise KeyError(name)
        path = os.path.join(self._dir(job_id), name)
        if not os.path.exists(path):
            raise KeyError(name)
        return path

    def delete(self, job_id):
        """Delete one finished experiment (folder and files). Returns the bytes freed."""
        status = self.get(job_id)
        if status["state"] in ACTIVE:
            raise ValueError("an experiment that is queued or running cannot be deleted")
        job_dir = self._dir(job_id)
        size = _folder_size(job_dir)
        _remove_tree(job_dir)
        return size

    def delete_all(self, allowed=None):
        """Delete every finished experiment for which ``allowed(status)`` is true (all if None);
        queued and running ones are kept.
        Returns {"deleted": n, "skipped": n_active, "failed": [ids], "freed_bytes": b}."""
        out = {"deleted": 0, "skipped": 0, "failed": [], "freed_bytes": 0}
        for status in self.list():
            if allowed is not None and not allowed(status):
                continue
            if status["state"] in ACTIVE:
                out["skipped"] += 1
                continue
            try:
                out["freed_bytes"] += self.delete(status["id"])
                out["deleted"] += 1
            except (KeyError, ValueError, OSError):
                out["failed"].append(status["id"])
        return out

    def usage(self):
        """Number of experiments and disk space they take, in bytes."""
        names = [n for n in os.listdir(self.results_dir) if os.path.isdir(os.path.join(self.results_dir, n))]
        return {"experiments": len(names),
                "bytes": sum(_folder_size(os.path.join(self.results_dir, n)) for n in names)}

    def _check_crash(self, future, job_dir):
        """If the worker process died (e.g. the OpenGL driver aborted while recording a
        video), mark the experiment as failed instead of leaving it 'running' forever."""
        exc = future.exception() if not future.cancelled() else None
        if exc is None:
            return
        try:
            with open(os.path.join(job_dir, STATUS), encoding="utf-8") as f:
                state = json.load(f).get("state")
        except (OSError, ValueError):
            state = None
        if state in ACTIVE:
            write_status(job_dir, state="error", finished=time.time(),
                         error=("the simulation process stopped unexpectedly"
                                + (" (possibly while recording the video: try without video)"
                                   if self._asked_video(job_dir) else "")
                                + f": {type(exc).__name__}"))
        if isinstance(exc, BrokenProcessPool):
            self._pool = None

    @staticmethod
    def _asked_video(job_dir):
        try:
            with open(os.path.join(job_dir, "request.json"), encoding="utf-8") as f:
                return bool(json.load(f).get("video"))
        except (OSError, ValueError):
            return False

    def _mark_interrupted(self):
        for s in self.list():
            if s["state"] in ACTIVE and "id" in s:
                write_status(self._dir(s["id"]), state="error",
                             error="interrupted: the server was restarted before it finished")
