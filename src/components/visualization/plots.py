"""Static result figures."""

import os

import numpy as np
import matplotlib.pyplot as plt


def plot_worst_lap(path, trajectory, lap_number, rms, title, filename=None, show=True):
    """Reference path vs. the trajectory driven during the lap with the largest RMS error."""
    traj = np.array(trajectory)
    fig = plt.figure(figsize=(8, 8))
    plt.plot(path[:, 0], path[:, 1], "b--", lw=1.5, label="Reference trajectory")
    plt.plot(traj[:, 0], traj[:, 1], "r-", lw=1.5, label="Driven trajectory")
    plt.scatter(traj[0, 0], traj[0, 1], c="green", marker="o", s=70, zorder=5, label="Lap start")
    plt.scatter(traj[-1, 0], traj[-1, 1], c="black", marker="x", s=70, zorder=5, label="Lap end")
    plt.title(f"{title} - worst lap: #{lap_number}  |  lateral RMS error: {rms * 100:.3f} cm")
    plt.xlabel("X [m]")
    plt.ylabel("Y [m]")
    plt.axis("equal")
    plt.grid(True, alpha=0.4)
    plt.legend(loc="best")
    plt.tight_layout()
    if filename:
        os.makedirs(os.path.dirname(os.path.abspath(filename)), exist_ok=True)
        plt.savefig(filename, dpi=150)
        print(f"[PLOT] worst lap = #{lap_number} | RMS = {rms * 100:.3f} cm -> {filename}")
    if show:
        plt.show()
    plt.close(fig)


# ------------------------------------------------------------------------------
# helpers used by the notebooks
# ------------------------------------------------------------------------------
# fixed categorical order (validated for colour-vision deficiency); colour follows
# the controller / scenario, never its rank
COLORS = {"lqr": "#2a78d6", "mpc": "#eb6834", "cascade": "#1baf7a"}
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4"]
REFERENCE = "#8a8a85"
LABELS = {"lqr": "LQR puro", "mpc": "MPC puro", "cascade": "Cascada MPC + LQR"}


def style_axes(ax, xlabel=None, ylabel=None, title=None):
    ax.grid(True, color="#e4e3df", lw=0.6)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    if xlabel:
        ax.set_xlabel(xlabel)
    if ylabel:
        ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title, loc="left", fontsize=11)
    return ax


def plot_trajectory(ax, res, label=None, color=None, estimated=False, lw=1.6):
    """Reference path and driven (true) trajectory; optionally the estimated one."""
    path = res["path"]
    ax.plot(path[:, 0], path[:, 1], "--", color=REFERENCE, lw=1.0, label="Referencia")
    ax.plot(res["x"], res["y"], color=color or SERIES[0], lw=lw, label=label or "Recorrida (real)")
    if estimated:
        ax.plot(res["x_est"], res["y_est"], ":", color=SERIES[3], lw=lw, label="Estimada por el controlador")
    ax.set_aspect("equal")
    style_axes(ax, "x [m]", "y [m]")
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.30), ncol=3, frameon=False)
    return ax


def plot_signals(results, labels=None, colors=None, keys=("e_lat", "v", "delta", "torque")):
    """Time series of several runs stacked in one figure (one panel per signal)."""
    meta = {"e_lat": ("Error lateral [cm]", 100.0), "v": ("Velocidad [m/s]", 1.0),
            "delta": ("Dirección [grados]", 57.29577951308232), "torque": ("Torque [N m]", 1.0)}
    fig, axes = plt.subplots(len(keys), 1, figsize=(10, 2.1 * len(keys)), sharex=True)
    axes = np.atleast_1d(axes)
    for i, res in enumerate(results):
        lab = labels[i] if labels else None
        col = colors[i] if colors else SERIES[i % len(SERIES)]
        for ax, k in zip(axes, keys):
            ax.plot(res["t"], res[k] * meta[k][1], color=col, lw=0.9, label=lab)
    for ax, k in zip(axes, keys):
        style_axes(ax, ylabel=meta[k][0])
    axes[-1].set_xlabel("Tiempo [s]")
    if labels:
        axes[0].legend(fontsize=8, ncol=len(results), frameon=False, loc="upper right")
    fig.tight_layout()
    return fig, axes


def summary_table(rows, columns=None):
    """Print a list of dicts as an aligned text table (no pandas needed)."""
    columns = columns or list(rows[0])
    def fmt(v):
        if isinstance(v, float):
            return "-" if np.isnan(v) else f"{v:.3f}"
        return "-" if v is None else str(v)
    cells = [[fmt(r.get(c)) for c in columns] for r in rows]
    widths = [max(len(c), *(len(row[i]) for row in cells)) for i, c in enumerate(columns)]
    line = "  ".join(c.ljust(w) for c, w in zip(columns, widths))
    print(line)
    print("-" * len(line))
    for row in cells:
        print("  ".join(v.ljust(w) for v, w in zip(row, widths)))
