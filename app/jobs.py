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
import time
import uuid
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool

from app import settings
from app.worker import STATUS, run_experiment, write_status

ACTIVE = ("queued", "running")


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

    def submit(self, request):
        """Validate and queue an ``ExperimentRequest``; returns the status dict."""
        cfg = request.build_config()             # ValueError/KeyError if invalid
        if sum(1 for s in self.list() if s["state"] in ACTIVE) >= settings.MAX_QUEUE:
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
                              shape=cfg["track"]["shape"], video=request.video)
        try:
            future = self.pool.submit(run_experiment, job_dir, cfg, request.video)
        except BrokenProcessPool:                   # a previous worker died: start a new pool
            self._pool = None
            future = self.pool.submit(run_experiment, job_dir, cfg, request.video)
        future.add_done_callback(lambda f, d=job_dir: self._check_crash(f, d))
        return status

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
        status = self.get(job_id)
        if status["state"] in ACTIVE:
            raise ValueError("an experiment that is queued or running cannot be deleted")
        shutil.rmtree(self._dir(job_id))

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
