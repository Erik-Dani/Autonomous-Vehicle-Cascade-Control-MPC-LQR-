"""
Request model of an experiment and validation of the parameter overrides.

An experiment is: controller + scenario + simulated time + seed, plus optional
changes to the controller parameters (``params``) and to the digital-twin
model (``uncertainty``). Only keys that already exist in the default
configuration are accepted, and every value must have the same type as its
default (number, list of the same length, bool, text).
"""

import math
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator

from app import limits, settings
from src.api import load_config
from src.components.course.tracks import SHAPES, build_track, check_track


class ExperimentRequest(BaseModel):
    controller: Literal["lqr", "mpc", "cascade"] = "cascade"
    scenario: Literal["nominal", "digital_twin"] = "nominal"
    time: float = Field(30.0, gt=0, description="simulated time [s]")
    seed: int = Field(0, ge=0, le=2**31 - 1)
    track: dict[str, Any] = Field(default_factory=dict,
                                  description="course changes, e.g. {\"shape\": \"circle\", \"radius\": 0.8}")
    params: dict[str, Any] = Field(default_factory=dict, description="controller parameter changes")
    uncertainty: dict[str, Any] = Field(default_factory=dict, description="digital-twin changes")
    label: Optional[str] = Field(None, max_length=80, description="free text to identify the run")
    video: bool = Field(False, description="record a real-time MP4 video of the MuJoCo simulation")

    @field_validator("time")
    @classmethod
    def _time_limit(cls, v):
        if v > settings.MAX_TIME:
            raise ValueError(f"time must be <= {settings.MAX_TIME:g} s")
        return v

    @model_validator(mode="after")
    def _video_limit(self):
        if self.video and self.time > settings.MAX_VIDEO_TIME:
            raise ValueError(f"with video, time must be <= {settings.MAX_VIDEO_TIME:g} s")
        return self

    def base_file(self):
        return settings.config_file(self.controller, self.scenario)

    def build_config(self):
        """Complete configuration of the run; raises ValueError if an override is invalid."""
        base = load_config(self.base_file())
        over = {"sim": {"time": self.time, "seed": self.seed},
                "track": check_overrides(base["track"], self.track, "track"),
                "params": check_overrides(base["params"], self.params, "params"),
                "uncertainty": check_overrides(base["uncertainty"], self.uncertainty, "uncertainty")}
        cfg = load_config(self.base_file(), over)
        if cfg["track"]["shape"] not in SHAPES:
            raise ValueError(f"track.shape must be one of {list(SHAPES)}")
        bad = limits.violations(cfg)
        if bad:
            raise ValueError("; ".join(f"{path} = {value} is out of range "
                                       f"({limits.describe(lo, hi, lang='en')})"
                                       for path, value, lo, hi in bad))
        check_track(build_track(**cfg["track"]))       # rejects curves tighter than the car can turn
        return cfg


class BatchRequest(ExperimentRequest):
    """The same experiment repeated with consecutive seeds: ``seed``, ``seed + 1``, ..."""
    runs: int = Field(5, ge=2, description="number of runs (seeds); at most PLATFORM_MAX_BATCH")

    @model_validator(mode="after")
    def _batch_limits(self):
        if self.runs > settings.MAX_BATCH:
            raise ValueError(f"runs must be <= {settings.MAX_BATCH}")
        if self.video:
            raise ValueError("a batch cannot record video; launch a single run with video instead")
        return self

    def single(self):
        """The request of one run (without ``runs``)."""
        return ExperimentRequest(**self.model_dump(exclude={"runs"}))


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def check_overrides(default, over, where):
    """Check that ``over`` only changes existing keys of ``default`` with values of the same type.

    Returns a clean copy (integers stay integers, numbers become float).
    """
    if not isinstance(over, dict):
        raise ValueError(f"{where} must be an object")
    clean = {}
    for key, value in over.items():
        name = f"{where}.{key}"
        if key not in default:
            raise ValueError(f"unknown key '{name}'; valid keys: {sorted(default)}")
        ref = default[key]
        if isinstance(ref, dict):
            clean[key] = check_overrides(ref, value, name)
        elif isinstance(ref, bool):
            if not isinstance(value, bool):
                raise ValueError(f"{name} must be true or false")
            clean[key] = value
        elif _is_number(ref):
            if not _is_number(value):
                raise ValueError(f"{name} must be a finite number")
            if isinstance(ref, int):
                if not float(value).is_integer():
                    raise ValueError(f"{name} must be an integer")
                clean[key] = int(value)
            else:
                clean[key] = float(value)
        elif isinstance(ref, list):
            if (not isinstance(value, list) or len(value) != len(ref)
                    or not all(_is_number(v) for v in value)):
                raise ValueError(f"{name} must be a list of {len(ref)} numbers")
            clean[key] = [float(v) for v in value]
        elif isinstance(ref, str):
            if not isinstance(value, str) or len(value) > 40:
                raise ValueError(f"{name} must be a short text")
            clean[key] = value
        else:
            raise ValueError(f"{name} cannot be changed")
    return clean
