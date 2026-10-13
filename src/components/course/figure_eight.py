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


def build_track(num_points=400, scale=1.3, reverse=False, mirror_y=False, start_at_max_x=False):
    """Figure-eight course as used by the simulations.

    ``reverse`` flips the direction of travel, ``mirror_y`` reflects the course
    about the x axis and ``start_at_max_x`` makes the first point the rightmost one.
    """
    path = generate_figure_eight(num_points=num_points, scale=scale)
    if reverse:
        path = path[::-1].copy()
    if mirror_y:
        path[:, 1] = -path[:, 1]
    if start_at_max_x:
        path = np.roll(path, -int(np.argmax(path[:, 0])), axis=0)
    return path
