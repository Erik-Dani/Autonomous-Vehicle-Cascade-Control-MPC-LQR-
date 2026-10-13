"""
Run a simulation described by a YAML configuration file.

    python run.py configs/cascade.yaml                 # MuJoCo viewer
    python run.py configs/cascade_noise.yaml --headless --time 40
    python run.py configs/lqr.yaml --headless --out results/lqr_test

The results are always written as text files (timeseries.csv,
summary.json, config.yaml) to --out (default: results/<config name>/).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.api import build_runner, load_config, save_results, summarize  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="Run a simulation from a YAML configuration")
    ap.add_argument("config", help="YAML file, e.g. configs/cascade.yaml")
    ap.add_argument("--headless", action="store_true", help="run without the viewer and save text results")
    ap.add_argument("--time", type=float, help="simulated time [s] (overrides sim.time)")
    ap.add_argument("--seed", type=int, help="random seed (overrides sim.seed)")
    ap.add_argument("--gif", help="record an animated GIF to this file")
    ap.add_argument("--out", help="output folder for the text results")
    ap.add_argument("--no-plot", action="store_true", help="do not show the worst-lap figure")
    ap.add_argument("--quiet", action="store_true", help="only print the final summary")
    args = ap.parse_args()

    over = {"sim": {}}
    if args.time is not None:
        over["sim"]["time"] = args.time
    if args.seed is not None:
        over["sim"]["seed"] = args.seed
    cfg = load_config(args.config, over)
    name = os.path.splitext(os.path.basename(args.config))[0]
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", name)

    res = build_runner(cfg).run(sim_time=cfg["sim"]["time"], headless=args.headless, gif=args.gif,
                                plot=not args.no_plot and not args.headless, verbose=not args.quiet,
                                figure_path=os.path.join(out, "worst_lap.png"))
    res["config"] = cfg
    save_results(res, out)
    print(json.dumps(summarize(res), indent=2))
    print(f"Results written to {out}")


if __name__ == "__main__":
    main()
