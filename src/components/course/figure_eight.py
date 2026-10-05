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
