"""
Figure-eight reference course (lemniscate of Bernoulli).

    x(t) = a cos t / (1 + sin^2 t)
    y(t) = a sin t cos t / (1 + sin^2 t),     t in [0, 2*pi]
"""

import numpy as np


def generate_figure_eight(num_points=300, scale=1.5):
    """Return an (N, 2) array of points on a lemniscate centred at the origin."""
    t = np.linspace(0, 2 * np.pi, num_points)
    x = (scale * np.cos(t)) / (1 + np.sin(t) ** 2)
    y = (scale * np.sin(t) * np.cos(t)) / (1 + np.sin(t) ** 2)
    return np.vstack((x, y)).T


def build_track(num_points=400, scale=1.3, reverse=False, mirror_y=False, start_at_max_x=False, **kwargs):
    """Kept for compatibility: same as ``tracks.build_track`` (figure-eight unless ``shape`` is given).

    Accepts every key of a configuration's ``track`` block, so ``build_track(**cfg["track"])``
    works with any course.
    """
    from src.components.course.tracks import build_track as _build
    return _build(num_points=num_points, scale=scale, reverse=reverse, mirror_y=mirror_y,
                  start_at_max_x=start_at_max_x, **kwargs)
