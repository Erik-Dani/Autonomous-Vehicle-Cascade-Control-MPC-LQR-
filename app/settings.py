"""
Settings of the web platform, read from environment variables.

Every value has a default, so nothing needs to be configured to run it locally.

    PLATFORM_RESULTS_DIR   folder where experiments are stored   (results/web)
    PLATFORM_WORKERS       simulations run at the same time       (1)
    PLATFORM_MAX_QUEUE     queued + running experiments allowed   (20)
    PLATFORM_MAX_TIME      longest simulated time per run [s]     (120)
    PLATFORM_EXECUTOR      "process" (default) or "thread" (tests)
"""

import os

from src.components.vehicle.mujoco_car import REPO_ROOT

VERSION = "0.1.0"

RESULTS_DIR = os.environ.get("PLATFORM_RESULTS_DIR", os.path.join(REPO_ROOT, "results", "web"))
WORKERS = int(os.environ.get("PLATFORM_WORKERS", "1"))
MAX_QUEUE = int(os.environ.get("PLATFORM_MAX_QUEUE", "20"))
MAX_TIME = float(os.environ.get("PLATFORM_MAX_TIME", "120"))
EXECUTOR = os.environ.get("PLATFORM_EXECUTOR", "process")

# configuration file used for each (controller, scenario)
SCENARIOS = {
    "nominal": "configs/{controller}.yaml",
    "digital_twin": "configs/{controller}_digital_twin.yaml",
}

# files of an experiment that can be downloaded
FILES = {
    "timeseries.csv": "text/csv",
    "summary.json": "application/json",
    "config.yaml": "text/yaml",
    "plot.svg": "image/svg+xml",
}
