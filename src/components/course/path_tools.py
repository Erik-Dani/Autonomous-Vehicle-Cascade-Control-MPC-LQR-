"""
Geometric helpers for tracking a closed reference path.

* Arc-length parametrisation and look-ahead **by distance** (not by index),
  so the effective preview is independent of the point density of the path.
* Windowed nearest-point search (avoids index jumps at the figure-eight crossing).
* Local curvature (3-point circumcircle) and a curvature-based speed profile.
* A signed lateral (cross-track) error metric shared by all three simulations,
  so their results are directly comparable.
"""

import numpy as np


# ------------------------------------------------------------------------------
# Arc length / look-ahead
# ------------------------------------------------------------------------------
def build_arclength(path):
    """Return ``(s_acc, total_length)`` for a closed path.

    ``s_acc[i]`` is the arc length from point 0 to point i.
    """
    nxt = np.roll(path, -1, axis=0)
    segments = np.linalg.norm(nxt - path, axis=1)
    s_acc = np.concatenate(([0.0], np.cumsum(segments)))[:-1]
    return s_acc, float(np.sum(segments))


def lookahead_index(s_acc, total_length, idx_start, distance):
    """Index of the point ~``distance`` metres of arc ahead of ``idx_start`` (wraps around)."""
    n = len(s_acc)
    target = (s_acc[idx_start] + distance) % total_length
    return int(np.searchsorted(s_acc, target)) % n


# ------------------------------------------------------------------------------
# Nearest point
# ------------------------------------------------------------------------------
def nearest_index_local(position, path, idx_prev, window=15):
    """Nearest path index, searching only ``window`` points around ``idx_prev``.

    Restricting the search prevents the index from jumping to the other branch
    of the figure-eight at the central crossing.
    """
    n = len(path)
    idx_window = [(idx_prev + i) % n for i in range(-window, window + 1)]
    dist = np.linalg.norm(path[idx_window] - position, axis=1)
    return idx_window[int(np.argmin(dist))]


# ------------------------------------------------------------------------------
# Curvature / speed profile
# ------------------------------------------------------------------------------
def curvature_profile(path):
    """Unsigned curvature at every point from the circumcircle of (i-2, i, i+2)."""
    n = len(path)
    k = np.zeros(n)
    for i in range(n):
        p1, p2, p3 = path[i - 2], path[i], path[(i + 2) % n]
        a = np.linalg.norm(p1 - p2)
        b = np.linalg.norm(p2 - p3)
        c = np.linalg.norm(p3 - p1)
        area = 0.5 * abs(p1[0] * (p2[1] - p3[1]) + p2[0] * (p3[1] - p1[1]) + p3[0] * (p1[1] - p2[1]))
        k[i] = (4.0 * area) / (a * b * c + 1e-6)
    return k


def speed_profile(path, v_max=0.38, v_min=0.20, curvature_factor=0.9):
    """Curvature-based reference speed ``v = clip(v_max / (1 + c*k), v_min, v_max)``.

    Returns ``(speeds, curvatures)``.
    """
    k = curvature_profile(path)
    v = np.clip(v_max / (1.0 + curvature_factor * k), v_min, v_max)
    return v, k


# ------------------------------------------------------------------------------
# Error metric
# ------------------------------------------------------------------------------
def lateral_error(path, idx_nearest, x, y, yaw):
    """Signed cross-track error in the vehicle frame (positive = path to the left)."""
    dx = path[idx_nearest, 0] - x
    dy = path[idx_nearest, 1] - y
    return -np.sin(yaw) * dx + np.cos(yaw) * dy


class LapTracker:
    """Counts laps with an arc-length *odometer* and keeps the worst lap (max RMS error).

    A lap is only counted once the vehicle has actually travelled one track
    length, which is robust to the nearest index flickering near the start
    point (path[0] and path[-1] are spatially very close on a closed curve).
    """

    def __init__(self, s_acc, total_length, verbose=True):
        self.s_acc = s_acc
        self.total_length = total_length
        self.verbose = verbose
        self.reset()

    def reset(self):
        self.s_prev = self.s_acc[0]
        self.distance = 0.0
        self.lap = 1
        self._traj = []
        self._sum_e2 = 0.0
        self._n = 0
        self.lap_rms = []                # RMS error of every completed lap [m]
        self.worst_rms = -1.0
        self.worst_traj = None
        self.worst_lap = None

    def update(self, idx_nearest, x, y, e_lat):
        """Register one sample. Returns the RMS of the lap if one was just completed."""
        self._traj.append((x, y))
        self._sum_e2 += e_lat ** 2
        self._n += 1

        s = self.s_acc[idx_nearest]
        ds = s - self.s_prev
        if ds < -self.total_length / 2:      # crossed the array seam (end -> start)
            ds += self.total_length
        elif ds > self.total_length / 2:
            ds -= self.total_length
        self.distance += ds
        self.s_prev = s

        if self.distance >= self.total_length:
            rms = float(np.sqrt(self._sum_e2 / max(self._n, 1)))
            self.lap_rms.append(rms)
            if rms > self.worst_rms:
                self.worst_rms, self.worst_traj, self.worst_lap = rms, list(self._traj), self.lap
            if self.verbose:
                print(f"[LAP COMPLETE] #{self.lap} | lateral RMS error: {rms * 100:.3f} cm | samples: {self._n}")
            self.lap += 1
            self.distance -= self.total_length     # keep the remainder
            self._traj, self._sum_e2, self._n = [], 0.0, 0
            return rms
        return None
