"""
High-level interface of the project.

Everything a user (or a Jupyter notebook) needs is here: read a YAML
configuration, run a simulation, summarise and save the results.

    from src.api import simulate, summarize
    res = simulate("configs/cascade.yaml", time=40)
    print(summarize(res))

Configuration files are plain text (YAML); see configs/ and
doc/ARQUITECTURA.md for the meaning of every key. Any key that is not given
takes its default value, so a configuration only needs what changes.
"""

import copy
import csv
import importlib
import json
import os

import numpy as np
import yaml

from src.components import uncertainty as unc
from src.components.vehicle.mujoco_car import REPO_ROOT, model_timestep

CONTROLLERS = {
    "lqr": "src.simulations.lqr_tracking.lqr_tracking",
    "mpc": "src.simulations.mpc_tracking.mpc_tracking",
    "cascade": "src.simulations.cascade_mpc_lqr.cascade_mpc_lqr",
}

LOST_TRACK_M = 0.30      # |lateral error| above which the car is considered off the track [m]

LOG_KEYS = ("t", "x", "y", "yaw", "v", "delta", "torque", "e_lat",
            "x_est", "y_est", "yaw_est", "v_est", "delta_applied", "torque_applied")


# ------------------------------------------------------------------------------
# configuration
# ------------------------------------------------------------------------------
def _module(controller):
    if controller not in CONTROLLERS:
        raise ValueError(f"unknown controller '{controller}'; use one of {list(CONTROLLERS)}")
    return importlib.import_module(CONTROLLERS[controller])


def default_config(controller="cascade"):
    """Complete configuration with every default value for ``controller``."""
    m = _module(controller)
    return {
        "controller": controller,
        "sim": {"time": 60.0, "seed": 0},
        "track": copy.deepcopy(m.DEFAULT_TRACK),
        "params": copy.deepcopy(m.DEFAULT_PARAMS),
        "uncertainty": copy.deepcopy(unc.DEFAULTS),
    }


def _merge(base, new, where="config"):
    """Recursive merge of ``new`` onto ``base``; unknown keys raise an error."""
    out = copy.deepcopy(base)
    for k, v in (new or {}).items():
        if k not in out:
            raise KeyError(f"unknown key '{k}' in {where}; valid keys: {sorted(out)}")
        out[k] = _merge(out[k], v, f"{where}.{k}") if isinstance(out[k], dict) and isinstance(v, dict) else v
    return out


def load_config(source, overrides=None):
    """Read a YAML file (path) or a dict and fill in the defaults.

    ``overrides`` is a nested dict applied on top, e.g. ``{"sim": {"time": 20}}``.
    """
    if isinstance(source, dict):
        user = copy.deepcopy(source)
    else:
        path = source if os.path.isabs(source) or os.path.exists(source) else os.path.join(REPO_ROOT, source)
        with open(path, encoding="utf-8") as f:
            user = yaml.safe_load(f) or {}
    controller = user.get("controller", "cascade")
    cfg = _merge(default_config(controller), user)
    return _merge(cfg, overrides or {})


# ------------------------------------------------------------------------------
# simulation
# ------------------------------------------------------------------------------
def build_runner(cfg):
    """SimulationRunner ready to run, built from a complete configuration."""
    u = cfg["uncertainty"]
    uncertainty = unc.Uncertainty(u, model_timestep(), seed=cfg["sim"]["seed"]) if u["enabled"] else None
    return _module(cfg["controller"]).make_runner(params=cfg["params"], track=cfg["track"],
                                                  uncertainty=uncertainty)


def simulate(source, time=None, seed=None, verbose=False, overrides=None, **run_kwargs):
    """Run one simulation without viewer and return the results dict.

    ``source``: YAML path or dict. ``time``/``seed`` override ``sim.time``/``sim.seed``.
    Extra keyword arguments go to ``SimulationRunner.run`` (e.g. ``gif="out.gif"``).
    The returned dict contains the time series (see LOG_KEYS), the lap statistics
    and the configuration actually used (``res["config"]``).
    """
    over = copy.deepcopy(overrides or {})
    if time is not None:
        over.setdefault("sim", {})["time"] = time
    if seed is not None:
        over.setdefault("sim", {})["seed"] = seed
    cfg = load_config(source, over)
    runner = build_runner(cfg)
    kw = dict(headless=True, plot=False, verbose=verbose)
    kw.update(run_kwargs)
    res = runner.run(sim_time=cfg["sim"]["time"], **kw)
    res["config"] = cfg
    return res


def summarize(res, skip=2.0):
    """Scalar metrics of a run (errors in cm). The first ``skip`` seconds are ignored."""
    m = res["t"] > skip
    if not m.any():                       # very short run: use every sample
        m = np.ones_like(res["t"], dtype=bool)
    laps = np.array(res["lap_rms"]) * 100
    pos_err = np.hypot(res["x_est"] - res["x"], res["y_est"] - res["y"])
    return {
        "controller": res["config"]["controller"] if "config" in res else res.get("title"),
        "laps": int(len(laps)),
        "mean_lap_rms_cm": float(laps.mean()) if len(laps) else float("nan"),
        "worst_lap_rms_cm": float(laps.max()) if len(laps) else float("nan"),
        "rms_cm": float(np.sqrt(np.mean(res["e_lat"][m] ** 2)) * 100),
        "max_abs_error_cm": float(np.abs(res["e_lat"][m]).max() * 100),
        "mean_speed": float(res["v"][m].mean()),
        "final_estimation_error_cm": float(pos_err[-1] * 100),
        "lost_track_at_s": (float(res["t"][np.argmax(np.abs(res["e_lat"]) > LOST_TRACK_M)])
                            if np.any(np.abs(res["e_lat"]) > LOST_TRACK_M) else None),
        "unstable_at_s": res.get("unstable_time"),
    }


def monte_carlo(source, seeds, time=None, **kw):
    """Repeat ``simulate`` with several seeds; returns the list of summaries."""
    return [dict(seed=int(s), **summarize(simulate(source, time=time, seed=int(s), **kw))) for s in seeds]


# ------------------------------------------------------------------------------
# text output
# ------------------------------------------------------------------------------
def save_results(res, out_dir):
    """Write ``timeseries.csv``, ``summary.json`` and ``config.yaml`` to ``out_dir``."""
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "timeseries.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(LOG_KEYS)
        w.writerows(zip(*(np.round(res[k], 6) for k in LOG_KEYS)))
    summary = summarize(res)
    summary["lap_rms_cm"] = [round(r * 100, 4) for r in res["lap_rms"]]
    summary["plant_factors"] = res.get("plant_factors")
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    if "config" in res:
        with open(os.path.join(out_dir, "config.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(res["config"], f, sort_keys=False, allow_unicode=True)
    return out_dir


def load_timeseries(path):
    """Read a ``timeseries.csv`` written by ``save_results`` into a dict of arrays."""
    data = np.genfromtxt(path, delimiter=",", names=True)
    return {k: data[k] for k in data.dtype.names}
