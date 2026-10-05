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
