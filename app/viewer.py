"""
Open the interactive MuJoCo viewer for an experiment.

The viewer is a window on the computer that runs the server, so it only makes
sense when the browser is on that same computer. It is allowed when
``PLATFORM_VIEWER=1`` (default) and the request comes from this computer
(127.0.0.1 / ::1); a remote visitor of an online server never gets it.

The experiment is replayed with ``run.py`` and its saved ``config.yaml``, so the
viewer shows exactly the same configuration and seed.
"""

import os
import subprocess
import sys

from app import settings
from src.components.vehicle.mujoco_car import REPO_ROOT

LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}


def available(request):
    """True if this request may open the viewer."""
    host = request.client.host if request.client else ""
    return settings.VIEWER and host in LOCAL_HOSTS


def open_viewer(job_dir):
    """Start ``run.py <job_dir>/config.yaml`` in a separate process (does not wait)."""
    config = os.path.join(job_dir, "config.yaml")
    if not os.path.exists(config):
        raise FileNotFoundError("the experiment has not finished yet")
    cmd = [sys.executable, os.path.join(REPO_ROOT, "run.py"), config, "--no-plot", "--quiet",
           "--out", os.path.join(job_dir, "visor")]
    kwargs = {"cwd": REPO_ROOT, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    return subprocess.Popen(cmd, **kwargs).pid
