import numpy as np
import pytest

from src.components.filters import LowPassFilter, SlewRateLimiter
from src.components.course.figure_eight import generate_figure_eight
from src.components.course.path_tools import (build_arclength, lookahead_index, nearest_index_local,
                                              curvature_profile, speed_profile, lateral_error,
                                              LapTracker)


def circle(r=1.0, n=720):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return np.c_[r * np.cos(t), r * np.sin(t)]


# ---------------- filters ----------------
def test_low_pass_converges_and_first_sample_passes():
    f = LowPassFilter(0.3)
    assert f.filter(2.0) == 2.0
    for _ in range(200):
        y = f.filter(5.0)
    assert y == pytest.approx(5.0, abs=1e-9)


def test_low_pass_alpha_override():
    f = LowPassFilter(0.1)
    f.filter(0.0)
    assert f.filter(1.0, alpha=1.0) == 1.0


def test_slew_rate_limits_step():
    s = SlewRateLimiter(0.1)
    s.limit(0.0)
    assert s.limit(1.0) == pytest.approx(0.1)
    assert s.limit(1.0) == pytest.approx(0.2)
    assert s.limit(-1.0, max_delta=0.5) == pytest.approx(-0.3)


# ---------------- path tools ----------------
def test_arclength_of_circle():
    _, length = build_arclength(circle(0.5))
    assert length == pytest.approx(2 * np.pi * 0.5, rel=1e-4)


def test_lookahead_wraps_around():
    path = circle(1.0)
    s, L = build_arclength(path)
    idx = lookahead_index(s, L, len(path) - 1, 0.1)
    assert 0 <= idx < 30


def test_curvature_of_circle():
    # coarse sampling: the 1e-6 regularisation in the denominator is negligible here
    k = curvature_profile(circle(0.8, n=90))
    assert np.allclose(k, 1 / 0.8, rtol=1e-3)


def test_curvature_regularisation_bias_on_dense_paths():
    # documented limitation (see doc/2_course_and_vehicle.md): with very dense
    # sampling a*b*c becomes comparable to 1e-6 and curvature is underestimated
    k = curvature_profile(circle(0.8, n=720))
    assert k.mean() < 0.9 * (1 / 0.8)


def test_speed_profile_bounds_and_monotonic_in_curvature():
    path = generate_figure_eight(900, 1.3)
    v, k = speed_profile(path, v_max=0.38, v_min=0.2, curvature_factor=0.9)
    assert v.min() >= 0.2 - 1e-12 and v.max() <= 0.38 + 1e-12
    assert v[np.argmax(k)] == pytest.approx(v.min())


def test_nearest_index_stays_on_branch_at_crossing():
    path = generate_figure_eight(400, 1.3)
    centre = 100                                 # t ~ pi/2 -> the crossing at the origin
    assert np.linalg.norm(path[centre]) < 0.02
    idx = nearest_index_local(np.array([0.0, 0.0]), path, centre - 3, window=15)
    assert abs(idx - centre) <= 15


def test_lateral_error_sign():
    path = np.array([[0.0, 0.1], [1.0, 0.1]])
    assert lateral_error(path, 0, 0.0, 0.0, 0.0) == pytest.approx(0.1)    # path to the left
    assert lateral_error(path, 0, 0.0, 0.2, 0.0) == pytest.approx(-0.1)   # path to the right


def test_lap_tracker_counts_laps_and_worst():
    path = circle(1.0, 100)
    s, L = build_arclength(path)
    lt = LapTracker(s, L, verbose=False)
    for lap in range(3):
        for i in range(100):
            lt.update(i, *path[i], 0.01 * (lap + 1))
    lt.update(0, *path[0], 0.0)
    assert len(lt.lap_rms) == 3
    assert lt.worst_lap == 3
    assert lt.worst_rms == pytest.approx(0.03, rel=0.05)


# ------------------------------------------------------------------ courses
from src.components.course.tracks import SHAPES, build_track, check_track, min_turn_radius  # noqa: E402


@pytest.mark.parametrize("shape", SHAPES)
def test_courses_are_closed_and_feasible(shape):
    path = build_track(shape=shape, num_points=900)
    gaps = np.linalg.norm(np.diff(np.vstack([path, path[:1]]), axis=0), axis=1)
    assert gaps.max() < 3 * np.median(gaps)          # no jump where the loop closes
    assert check_track(path) >= 0.25                  # default courses are well above the car's limit


def test_course_geometry():
    circle = build_track(shape="circle", num_points=400, radius=0.6)
    assert np.allclose(np.hypot(circle[:, 0], circle[:, 1]), 0.6)
    assert min_turn_radius(circle) == pytest.approx(0.6, rel=1e-3)
    flat = build_track(shape="wavy_oval", num_points=2000, waves=0, amplitude=0.0)
    assert np.allclose((flat[:, 0] / 1.4) ** 2 + (flat[:, 1] / 0.9) ** 2, 1.0, atol=1e-3)
    with pytest.raises(ValueError):
        check_track(build_track(shape="circle", radius=0.1))
    with pytest.raises(ValueError):
        build_track(shape="square")


def test_figure_eight_unchanged():
    from src.components.course.figure_eight import build_track as legacy, generate_figure_eight
    assert np.array_equal(build_track(num_points=900, scale=1.3, reverse=True, start_at_max_x=True),
                          legacy(num_points=900, scale=1.3, reverse=True, start_at_max_x=True))
    assert np.array_equal(build_track(num_points=400, scale=1.4), generate_figure_eight(400, 1.4))


def test_legacy_build_track_accepts_a_config_track_block():
    """Notebooks call ``figure_eight.build_track(**cfg["track"])`` with every key of the block."""
    from src.api import load_config
    from src.components.course.figure_eight import build_track as legacy
    for name in ("cascade", "lqr", "mpc", "cascade_circle", "cascade_wavy_oval"):
        track = load_config(f"configs/{name}.yaml")["track"]
        assert np.array_equal(legacy(**track), build_track(**track))
