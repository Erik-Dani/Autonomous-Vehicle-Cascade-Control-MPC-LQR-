"""
Signal-conditioning utilities shared by the controllers.

* ``LowPassFilter``   - first-order exponential (EMA) filter.
* ``SlewRateLimiter`` - bounds how much a signal may change per step.

Both accept an optional per-call override of their tuning parameter, which is
what allows *curvature-scheduled* smoothing in the cascade controller.
"""

import numpy as np


class LowPassFilter:
    """Exponential low-pass filter: ``y_k = alpha * x_k + (1 - alpha) * y_{k-1}``."""

    def __init__(self, alpha):
        self.alpha = alpha
        self.y = None

    def filter(self, x, alpha=None):
        """Filter one sample. ``alpha`` optionally overrides the default for this call."""
        a = self.alpha if alpha is None else alpha
        if self.y is None:
            self.y = x
        else:
            self.y = a * x + (1.0 - a) * self.y
        return self.y

    def reset(self, x=None):
        self.y = x


class SlewRateLimiter:
    """Limits the change of a signal to ``max_delta`` per call (anti steering-kick)."""

    def __init__(self, max_delta_per_step):
        self.max_delta = max_delta_per_step
        self.prev = None

    def limit(self, x, max_delta=None):
        """Rate-limit one sample. ``max_delta`` optionally overrides the default."""
        m = self.max_delta if max_delta is None else max_delta
        if self.prev is None:
            self.prev = x
            return x
        dx = np.clip(x - self.prev, -m, m)
        self.prev = self.prev + dx
        return self.prev

    def reset(self, x=None):
        self.prev = x
