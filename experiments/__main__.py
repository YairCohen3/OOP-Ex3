"""Algorithm experiments (task 12).

    python -m experiments run        # all runs -> results/experiments/runs.csv (resumable)
    python -m experiments analyze    # paired comparison tables -> results/experiments/summary.md
    python -m experiments plot       # charts -> docs/images/exp_*.png (needs matplotlib)
"""
import argparse
import json

OUT = "results/experiments/runs.csv"


def main():
    p = argparse.ArgumentParser(description="Compare the allocation algorithms.")
    p.add_argument("command", choices=["run", "analyze", "plot"])
    p.add_argument("--config", default="contract/example.config.json")
    p.add_argument("--processes", type=int, default=None, help="parallel workers (default: all cores)")
    args = p.parse_args()

    if args.command == "run":
        from experiments.runner import run_campaign
        with open(args.config, encoding="utf-8") as f:
            run_campaign(json.load(f), OUT, args.processes)
    elif args.command == "analyze":
        from experiments.analysis import write_summary
        print(write_summary(OUT, "results/experiments/summary.md"))
    else:
        from experiments.plots import plot_all
        for path in plot_all(OUT, "docs/images"):
            print("wrote", path)


if __name__ == "__main__":
    main()
