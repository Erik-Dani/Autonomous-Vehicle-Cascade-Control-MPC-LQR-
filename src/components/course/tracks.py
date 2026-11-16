"""
Reference courses. All of them are closed loops, so laps, the lap RMS and the
look-ahead by arc length work the same way on every course.

* ``figure_eight`` - lemniscate of Bernoulli (the original course of the project).
* ``circle``       - circle of constant curvature.
* ``wavy_oval``    - ellipse with sinusoidal waves along its normal (zig-zag on an oval).

``build_track(shape=..., ...)`` returns an (N, 2) array of points. The keys that
do not apply to the chosen shape are ignored, so a configuration can keep all of
them.
"""

import numpy as np

from src.components.course.figure_eight import generate_figure_eight

SHAPES = ("figure_eight", "circle", "wavy_oval")

# Minimum turning radius of the car: wheelbase / tan(max steering) = 0.07 / tan(0.52 rad) ~ 0.12 m.
# Courses whose tightest curve is below MIN_RADIUS are rejected (no controller could follow them).
MIN_RADIUS = 0.15


def _resample(points, num_points):
    """Resample a closed polyline into ``num_points`` points equally spaced in arc length."""
    closed = np.vstack([points, points[:1]])
    seg = np.linalg.norm(np.diff(closed, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    t = np.linspace(0.0, s[-1], num_points, endpoint=False)
    return np.column_stack([np.interp(t, s, closed[:, 0]), np.interp(t, s, closed[:, 1])])


def generate_circle(num_points=400, radius=0.8):
    """Circle of ``radius`` metres centred at the origin, counter-clockwise, starting at (radius, 0)."""
    t = np.linspace(0.0, 2.0 * np.pi, num_points, endpoint=False)
    return np.column_stack([radius * np.cos(t), radius * np.sin(t)])


def generate_wavy_oval(num_points=400, semi_axis_x=1.4, semi_axis_y=0.9, waves=8, amplitude=0.05):
    """Ellipse with ``waves`` sinusoidal waves of ``amplitude`` metres along its normal.

    The waves are spaced evenly along the arc length of the ellipse, and
    ``waves`` is an integer, so the course closes on itself without a jump.
    """
    dense = 20000
    t = np.linspace(0.0, 2.0 * np.pi, dense, endpoint=False)
    base = _resample(np.column_stack([semi_axis_x * np.cos(t), semi_axis_y * np.sin(t)]), dense)
    tangent = np.roll(base, -1, axis=0) - np.roll(base, 1, axis=0)
    tangent /= np.linalg.norm(tangent, axis=1)[:, None]
    normal = np.column_stack([tangent[:, 1], -tangent[:, 0]])          # outward (counter-clockwise course)
    phase = 2.0 * np.pi * int(waves) * np.arange(dense) / dense
    return _resample(base + normal * (amplitude * np.sin(phase))[:, None], num_points)


def min_turn_radius(path):
    """Radius of the tightest curve of a closed path [m] (circumcircle of consecutive points)."""
    p1, p2, p3 = np.roll(path, 1, axis=0), path, np.roll(path, -1, axis=0)
    a = np.linalg.norm(p1 - p2, axis=1)
    b = np.linalg.norm(p2 - p3, axis=1)
    c = np.linalg.norm(p3 - p1, axis=1)
    cross = np.abs((p2[:, 0] - p1[:, 0]) * (p3[:, 1] - p1[:, 1]) - (p2[:, 1] - p1[:, 1]) * (p3[:, 0] - p1[:, 0]))
    k = 2.0 * cross / np.maximum(a * b * c, 1e-12)
    return float(1.0 / max(k.max(), 1e-9))


def build_track(shape="figure_eight", num_points=400, scale=1.3, radius=0.8,
                semi_axis_x=1.4, semi_axis_y=0.9, waves=8, amplitude=0.05,
                reverse=False, mirror_y=False, start_at_max_x=False):
    """Course used by the simulations.

    ``scale`` is the semi-major axis of the figure-eight, ``radius`` the radius of
    the circle, and ``semi_axis_x``, ``semi_axis_y``, ``waves`` and ``amplitude``
    define the wavy oval. ``reverse`` flips the direction of travel, ``mirror_y``
    reflects the course about the x axis and ``start_at_max_x`` makes the first
    point the rightmost one.
    """
    if int(num_points) < 50:
        raise ValueError("track.num_points must be at least 50")
    if shape == "figure_eight":
        path = generate_figure_eight(num_points=num_points, scale=scale)
    elif shape == "circle":
        if radius <= 0:
            raise ValueError("track.radius must be positive")
        path = generate_circle(num_points=num_points, radius=radius)
    elif shape == "wavy_oval":
        if semi_axis_x <= 0 or semi_axis_y <= 0 or amplitude < 0 or int(waves) < 0:
            raise ValueError("track.semi_axis_x/semi_axis_y must be positive and waves/amplitude >= 0")
        path = generate_wavy_oval(num_points=num_points, semi_axis_x=semi_axis_x, semi_axis_y=semi_axis_y,
                                  waves=waves, amplitude=amplitude)
    else:
        raise ValueError(f"unknown track.shape '{shape}'; use one of {list(SHAPES)}")
    if reverse:
        path = path[::-1].copy()
    if mirror_y:
        path[:, 1] = -path[:, 1]
    if start_at_max_x:
        path = np.roll(path, -int(np.argmax(path[:, 0])), axis=0)
    return path


def check_track(path):
    """Raise ``ValueError`` if the tightest curve is below what the car can turn."""
    r = min_turn_radius(path)
    if r < MIN_RADIUS:
        raise ValueError(f"the tightest curve of the course has a radius of {r * 100:.1f} cm; "
                         f"the car needs at least {MIN_RADIUS * 100:.0f} cm "
                         "(use larger sizes, fewer waves or a smaller amplitude)")
    return r
