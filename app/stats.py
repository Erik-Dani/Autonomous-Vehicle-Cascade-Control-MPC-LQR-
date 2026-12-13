"""
Summaries of several experiments: a batch of seeds and a comparison.

A run is **valid** with the criterion of notebook 05: it did not leave the course,
the simulation stayed stable and the lateral error never exceeded 30 cm.
"""

import math

VALID_MAX_ERROR_CM = 30.0
# metrics summarized over the valid runs of a batch: (key, decimals)
METRICS = [("mean_lap_rms_cm", 3), ("rms_cm", 3), ("max_abs_error_cm", 3), ("mean_speed", 3), ("laps", 1)]


def is_valid(summary):
    return (bool(summary) and summary.get("lost_track_at_s") is None and summary.get("unstable_at_s") is None
            and (summary.get("max_abs_error_cm") or 0) <= VALID_MAX_ERROR_CM)


def _describe(values):
    values = [v for v in values if v is not None and math.isfinite(v)]
    if not values:
        return None
    n = len(values)
    mean = sum(values) / n
    std = math.sqrt(sum((v - mean) ** 2 for v in values) / (n - 1)) if n > 1 else 0.0
    return {"n": n, "mean": mean, "std": std, "min": min(values), "max": max(values)}


def batch_summary(runs):
    """Aggregate of the runs of a batch (status dicts).

    Returns {"runs", "done", "error", "active", "valid", "seeds_valid", "seeds_invalid",
    "metrics": {key: {"n","mean","std","min","max"} or None}} where the metrics are
    computed over the valid runs only.
    """
    done = [r for r in runs if r["state"] == "done"]
    valid = [r for r in done if is_valid(r.get("summary"))]
    return {"runs": len(runs), "done": len(done),
            "error": sum(r["state"] == "error" for r in runs),
            "active": sum(r["state"] in ("queued", "running") for r in runs),
            "valid": len(valid),
            "seeds_valid": [r["seed"] for r in valid],
            "seeds_invalid": [r["seed"] for r in done if r not in valid],
            "metrics": {key: _describe([(r.get("summary") or {}).get(key) for r in valid])
                        for key, _ in METRICS}}
