"""Figures of the platform (SVG): one experiment, and several experiments compared.

The figure of an experiment is drawn by the worker when the run ends (``plot.svg``, in
Spanish) and can be drawn again from its saved files in another language
(``plot_en.svg``). The comparison is drawn on request from the saved files.
"""

import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

COLORS = {"lqr": "#2a78d6", "mpc": "#eb6834", "cascade": "#1baf7a"}
REFERENCE = "#8a8a85"
ESTIMATE = "#eda100"
# categorical palette for a comparison (fixed order, validated for color-vision deficiencies
# with up to 8 lines; the comparison shows at most 6)
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17"]
STYLES = ["-", "--", "-.", ":", (0, (5, 1, 1, 1)), (0, (3, 1))]      # second encoding besides color

TEXT = {
    "es": dict(reference="referencia", vehicle="vehículo", estimate="estimado", traj="Trayectoria",
               elat="error lateral [cm]", elat_v="Error lateral y velocidad", real="real", est_v="estimada",
               comp="Comparación"),
    "en": dict(reference="reference", vehicle="vehicle", estimate="estimated", traj="Trajectory",
               elat="lateral error [cm]", elat_v="Lateral error and speed", real="actual", est_v="estimated",
               comp="Comparison"),
}


def _axes(figsize=(11, 4.6)):
    fig = plt.figure(figsize=figsize, constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.05, 1.4])
    ax_xy = fig.add_subplot(gs[:, 0])
    ax_e = fig.add_subplot(gs[0, 1])
    ax_v = fig.add_subplot(gs[1, 1], sharex=ax_e)
    return fig, ax_xy, ax_e, ax_v


def _finish(fig, axes, filename):
    for ax in axes:
        ax.grid(alpha=0.25, lw=0.6)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    fig.savefig(filename, format="svg")
    plt.close(fig)
    return filename


def experiment_figure(res, filename, lang="es"):
    T = TEXT.get(lang, TEXT["es"])
    controller = res["config"]["controller"]
    color = COLORS.get(controller, "#2a78d6")
    twin = res["config"]["uncertainty"]["enabled"]
    path = np.asarray(res["path"])
    fig, ax_xy, ax_e, ax_v = _axes()

    ax_xy.plot(path[:, 0], path[:, 1], color=REFERENCE, lw=1.2, ls="--", label=T["reference"])
    ax_xy.plot(res["x"], res["y"], color=color, lw=1.6, label=T["vehicle"])
    if twin:
        ax_xy.plot(res["x_est"], res["y_est"], color=ESTIMATE, lw=1.0, alpha=0.8, label=T["estimate"])
    ax_xy.set_aspect("equal", adjustable="datalim")
    ax_xy.set_xlabel("x [m]")
    ax_xy.set_ylabel("y [m]")
    ax_xy.set_title(T["traj"], loc="left", fontsize=11)
    ax_xy.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, frameon=False, fontsize=9)

    t = res["t"]
    ax_e.axhline(0, color=REFERENCE, lw=0.8)
    ax_e.plot(t, res["e_lat"] * 100, color=color, lw=1.2)
    ax_e.set_ylabel(T["elat"])
    ax_e.set_title(T["elat_v"], loc="left", fontsize=11)
    ax_e.tick_params(labelbottom=False)

    ax_v.plot(t, res["v"], color=color, lw=1.2, label=T["real"])
    if twin:
        ax_v.plot(t, res["v_est"], color=ESTIMATE, lw=0.8, alpha=0.8, label=T["est_v"])
        ax_v.legend(loc="upper right", frameon=False, fontsize=9)
    ax_v.set_xlabel("t [s]")
    ax_v.set_ylabel("v [m/s]")
    return _finish(fig, (ax_xy, ax_e, ax_v), filename)


def load_result(job_dir):
    """Time series, course and configuration of a finished experiment, from its files."""
    from src.api import load_config
    from src.components.course.tracks import build_track

    data = np.genfromtxt(os.path.join(job_dir, "timeseries.csv"), delimiter=",", names=True)
    cfg = load_config(os.path.join(job_dir, "config.yaml"))
    res = {name: data[name] for name in data.dtype.names}
    res["config"] = cfg
    res["path"] = build_track(**cfg["track"])
    return res


def figure_from_files(job_dir, lang):
    """Figure of a finished experiment in ``lang`` (cached as plot_<lang>.svg)."""
    if lang == "es":
        return os.path.join(job_dir, "plot.svg")
    filename = os.path.join(job_dir, f"plot_{lang}.svg")
    if not os.path.exists(filename):
        experiment_figure(load_result(job_dir), filename, lang)
    return filename


def comparison_figure(items, filename, lang="es"):
    """Several experiments on the same axes. ``items``: list of (job_dir, legend text)."""
    T = TEXT.get(lang, TEXT["es"])
    fig, ax_xy, ax_e, ax_v = _axes(figsize=(11, 5.2))
    paths = {}
    for i, (job_dir, name) in enumerate(items):
        res = load_result(job_dir)
        color, style = SERIES[i % len(SERIES)], STYLES[i % len(STYLES)]
        path = np.asarray(res["path"])
        key = path.shape, round(float(path[:, 0].max()), 4), round(float(path[:, 1].max()), 4)
        if key not in paths:                      # each different course drawn once, in gray
            paths[key] = path
            ax_xy.plot(path[:, 0], path[:, 1], color=REFERENCE, lw=1.0, ls="--",
                       label=T["reference"] if len(paths) == 1 else None)
        ax_xy.plot(res["x"], res["y"], color=color, lw=1.5, ls=style, label=f"{i + 1}. {name}")
        ax_e.plot(res["t"], res["e_lat"] * 100, color=color, lw=1.2, ls=style)
        ax_v.plot(res["t"], res["v"], color=color, lw=1.2, ls=style)
    ax_xy.set_aspect("equal", adjustable="datalim")
    ax_xy.set_xlabel("x [m]")
    ax_xy.set_ylabel("y [m]")
    ax_xy.set_title(T["traj"], loc="left", fontsize=11)
    ax_xy.legend(loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=9)
    ax_e.axhline(0, color=REFERENCE, lw=0.8)
    ax_e.set_ylabel(T["elat"])
    ax_e.set_title(T["elat_v"], loc="left", fontsize=11)
    ax_e.tick_params(labelbottom=False)
    ax_v.set_xlabel("t [s]")
    ax_v.set_ylabel("v [m/s]")
    return _finish(fig, (ax_xy, ax_e, ax_v), filename)
