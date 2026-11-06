"""Figure of one experiment: trajectory, lateral error and speed (SVG)."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

COLORS = {"lqr": "#2a78d6", "mpc": "#eb6834", "cascade": "#1baf7a"}
REFERENCE = "#8a8a85"
ESTIMATE = "#eda100"
NAMES = {"lqr": "LQR puro", "mpc": "MPC puro", "cascade": "Cascada MPC + LQR"}


def experiment_figure(res, filename):
    controller = res["config"]["controller"]
    color = COLORS.get(controller, "#2a78d6")
    twin = res["config"]["uncertainty"]["enabled"]
    path = np.asarray(res["path"])

    fig = plt.figure(figsize=(11, 4.6), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.05, 1.4])
    ax_xy = fig.add_subplot(gs[:, 0])
    ax_e = fig.add_subplot(gs[0, 1])
    ax_v = fig.add_subplot(gs[1, 1], sharex=ax_e)

    ax_xy.plot(path[:, 0], path[:, 1], color=REFERENCE, lw=1.2, ls="--", label="referencia")
    ax_xy.plot(res["x"], res["y"], color=color, lw=1.6, label="vehículo")
    if twin:
        ax_xy.plot(res["x_est"], res["y_est"], color=ESTIMATE, lw=1.0, alpha=0.8, label="estimado")
    ax_xy.set_aspect("equal", adjustable="datalim")
    ax_xy.set_xlabel("x [m]")
    ax_xy.set_ylabel("y [m]")
    ax_xy.set_title("Trayectoria", loc="left", fontsize=11)
    ax_xy.legend(loc="upper center", bbox_to_anchor=(0.5, -0.14), ncol=3, frameon=False, fontsize=9)

    t = res["t"]
    ax_e.axhline(0, color=REFERENCE, lw=0.8)
    ax_e.plot(t, res["e_lat"] * 100, color=color, lw=1.2)
    ax_e.set_ylabel("error lateral [cm]")
    ax_e.set_title("Error lateral y velocidad", loc="left", fontsize=11)
    ax_e.tick_params(labelbottom=False)

    ax_v.plot(t, res["v"], color=color, lw=1.2, label="real")
    if twin:
        ax_v.plot(t, res["v_est"], color=ESTIMATE, lw=0.8, alpha=0.8, label="estimada")
        ax_v.legend(loc="upper right", frameon=False, fontsize=9)
    ax_v.set_xlabel("t [s]")
    ax_v.set_ylabel("v [m/s]")

    for ax in (ax_xy, ax_e, ax_v):
        ax.grid(alpha=0.25, lw=0.6)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)

    fig.savefig(filename, format="svg")
    plt.close(fig)
    return filename
