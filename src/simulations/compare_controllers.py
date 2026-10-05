"""
Run the three controllers headless with the same error metric and produce
the comparison figures and table used in the README / doc/5_results.md.

Run:
    python src/simulations/compare_controllers.py --time 120
"""

import argparse
import json
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.append(ROOT)

from src.simulations.lqr_tracking import lqr_tracking  # noqa: E402
from src.simulations.mpc_tracking import mpc_tracking  # noqa: E402
from src.simulations.cascade_mpc_lqr import cascade_mpc_lqr  # noqa: E402

FIG_DIR = os.path.join(ROOT, "doc", "figures")
COLORS = {"Pure LQR": "#e8710a", "Pure MPC": "#1f77b4", "Cascade MPC + LQR": "#2ca02c"}
FILES = {"Pure LQR": "lqr", "Pure MPC": "mpc", "Cascade MPC + LQR": "mpc_lqr"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[1])
    ap.add_argument("--time", type=float, default=120.0, help="simulated seconds per controller")
    args = ap.parse_args()
    os.makedirs(FIG_DIR, exist_ok=True)

    results = {}
    for module in (lqr_tracking, mpc_tracking, cascade_mpc_lqr):
        runner = module.make_runner()
        print(f"Running {runner.title} for {args.time:.0f} s ...")
        r = runner.run(sim_time=args.time, headless=True, plot=False, verbose=False,
                       figure_path=os.path.join(FIG_DIR, f"worst_lap_{FILES[runner.title]}.png"))
        results[runner.title] = r

    # ---------------- figure ----------------
    fig = plt.figure(figsize=(13, 7.2))
    gs = fig.add_gridspec(2, 3, height_ratios=[0.8, 1])
    for j, (name, r) in enumerate(results.items()):
        ax = fig.add_subplot(gs[0, j])
        ax.plot(r["path"][:, 0], r["path"][:, 1], "k--", lw=1, label="reference")
        if r["worst_traj"] is not None:
            tr = np.array(r["worst_traj"])
            ax.plot(tr[:, 0], tr[:, 1], color=COLORS[name], lw=1.6, label=f"worst lap (#{r['worst_lap']})")
        ax.set_title(f"{name}\nworst-lap RMS = {r['worst_rms'] * 100:.2f} cm", fontsize=10)
        ax.set_aspect("equal")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=7, loc="lower center")
        ax.set_xlabel("x [m]")
    axe = fig.add_subplot(gs[1, 0:2])
    axv = fig.add_subplot(gs[1, 2])
    for name, r in results.items():
        axe.plot(r["t"], r["e_lat"] * 100, color=COLORS[name], lw=0.8, label=name)
        axv.plot(r["t"], r["v"], color=COLORS[name], lw=0.8, label=name)
    axe.set_xlabel("time [s]")
    axe.set_ylabel("lateral error [cm]")
    axe.grid(alpha=0.3)
    axe.legend(fontsize=8)
    axv.set_xlabel("time [s]")
    axv.set_ylabel("speed [m/s]")
    axv.grid(alpha=0.3)
    fig.tight_layout()
    out = os.path.join(FIG_DIR, "comparison.png")
    fig.savefig(out, dpi=130)
    print(f"Saved {out}")

    # ---------------- table ----------------
    summary = {}
    print("\n| Controller | Laps | Mean lap RMS [cm] | Worst lap RMS [cm] | Max abs error [cm] | Mean speed [m/s] |")
    print("|---|---|---|---|---|---|")
    for name, r in results.items():
        laps = np.array(r["lap_rms"]) * 100
        settle = r["t"] > 2.0                       # ignore the start-up transient
        row = dict(laps=int(len(laps)),
                   mean_lap_rms_cm=float(laps.mean()) if len(laps) else None,
                   worst_lap_rms_cm=float(laps.max()) if len(laps) else None,
                   max_abs_error_cm=float(np.abs(r["e_lat"][settle]).max() * 100),
                   mean_speed=float(r["v"][settle].mean()))
        summary[name] = row
        fmt = lambda v: "-" if v is None else f"{v:.3f}"  # noqa: E731
        print(f"| {name} | {row['laps']} | {fmt(row['mean_lap_rms_cm'])} | {fmt(row['worst_lap_rms_cm'])} | "
              f"{row['max_abs_error_cm']:.3f} | {row['mean_speed']:.3f} |")
    with open(os.path.join(FIG_DIR, "results.json"), "w") as f:
        json.dump(dict(sim_time_s=args.time, controllers=summary), f, indent=2)


if __name__ == "__main__":
    main()
