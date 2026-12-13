"""
Settings of the web platform, read from environment variables.

Every value has a default, so nothing needs to be configured to run it locally.

    PLATFORM_RESULTS_DIR   folder where experiments are stored   (results/web)
    PLATFORM_WORKERS       simulations run at the same time       (1)
    PLATFORM_MAX_QUEUE     queued + running experiments allowed   (20)
    PLATFORM_MAX_TIME      longest simulated time per run [s]     (120)
    PLATFORM_EXECUTOR      "process" (default) or "thread" (tests)
    PLATFORM_MAX_VIDEO_TIME longest simulated time with video [s]  (60)
    PLATFORM_MAX_BATCH     runs (seeds) in a batch                (10)
    PLATFORM_VIEWER        "1" lets a browser on the same computer open the
                           MuJoCo viewer; "0" disables it (online servers)  (1)
    PLATFORM_ALLOW_DELETE  "1" allows deleting experiments from the history
                           and the API; "0" disables it (public servers)  (1)
    PLATFORM_ADMIN_TOKEN   secret that lets a program delete any experiment
                           (header X-Admin-Token); the computer that runs
                           the server can always do it            (none)

Videos need off-screen OpenGL: on Windows/macOS it works as is; on a Linux
server without a screen set MUJOCO_GL=osmesa (or egl), as the Dockerfile does.
"""

import os

from src.components.vehicle.mujoco_car import REPO_ROOT

VERSION = "0.1.0"

RESULTS_DIR = os.environ.get("PLATFORM_RESULTS_DIR", os.path.join(REPO_ROOT, "results", "web"))
WORKERS = int(os.environ.get("PLATFORM_WORKERS", "1"))
MAX_QUEUE = int(os.environ.get("PLATFORM_MAX_QUEUE", "20"))
MAX_TIME = float(os.environ.get("PLATFORM_MAX_TIME", "120"))
EXECUTOR = os.environ.get("PLATFORM_EXECUTOR", "process")
MAX_VIDEO_TIME = float(os.environ.get("PLATFORM_MAX_VIDEO_TIME", "60"))
MAX_BATCH = int(os.environ.get("PLATFORM_MAX_BATCH", "10"))          # runs (seeds) per batch
MAX_COMPARE = 6                                                         # experiments per comparison
VIEWER = os.environ.get("PLATFORM_VIEWER", "1") == "1"
# allow deleting experiments from the history and the API (set to 0 in a public deployment
# where visitors should not be able to erase other people's results)
ALLOW_DELETE = os.environ.get("PLATFORM_ALLOW_DELETE", "1") == "1"
# visitors can delete only their own experiments; this token (or using the computer that runs
# the server) allows deleting any of them
ADMIN_TOKEN = os.environ.get("PLATFORM_ADMIN_TOKEN", "")
VIDEO = "recorrido.mp4"           # video of an experiment (H.264, needs imageio-ffmpeg)
VIDEO_GIF = "recorrido.gif"       # used instead when imageio-ffmpeg is not installed

# configuration file used for each (controller, scenario)
SCENARIOS = {
    "nominal": "configs/{controller}.yaml",
    "digital_twin": "configs/{controller}_digital_twin.yaml",
}
# exceptions: the pure LQR is only stable with the real sensors with its tuned
# setting (max_torque 0.01, v_target 0.45; see doc/es/5_resultados.md)
SCENARIO_FILES = {("lqr", "digital_twin"): "configs/lqr_digital_twin_tuned.yaml"}


def config_file(controller, scenario):
    """Base configuration file of (controller, scenario) on the platform."""
    return SCENARIO_FILES.get((controller, scenario)) or SCENARIOS[scenario].format(controller=controller)

# files of an experiment that can be downloaded
FILES = {
    "timeseries.csv": "text/csv",
    "summary.json": "application/json",
    "config.yaml": "text/yaml",
    "plot.svg": "image/svg+xml",
    VIDEO: "video/mp4",
    VIDEO_GIF: "image/gif",
}
