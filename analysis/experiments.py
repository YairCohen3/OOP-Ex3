"""Algorithm comparison (task 12): every algorithm on the same passengers, over traffic patterns,
loads and seeds, then a paired comparison.

    python -m analysis.experiments run        # all runs -> results/experiments/runs.csv (resumable)
    python -m analysis.experiments analyze    # comparison tables -> results/experiments/summary.md
    python -m analysis.experiments plot       # charts -> docs/images/exp_*.png (needs matplotlib)

Runs already in runs.csv are skipped, so an interrupted campaign continues where it stopped.
"""
import argparse
import copy
import csv
import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

from algorithm.dispatcher import ALGORITHMS
from analysis.metrics import Metrics
from generator.request_generator import RequestGenerator
from simulator.simulator import Simulator

OUT = "results/experiments/runs.csv"

# --- running --------------------------------------------------------------------------------------

PATTERNS = ["up_peak", "down_peak", "lunch", "interfloor"]
RATES = [4, 8, 12, 16]            # requests per minute
SEEDS = list(range(1, 11))
DURATION_S = 1800
FIELDS = ["algorithm", "pattern", "rate", "seed", "passengers", "mean_total", "p95_total",
          "max_total", "mean_wait", "max_wait", "retries", "unfinished", "runtime_s"]


def run_one(job):
    """One simulation. The seed drives both the requests and the boarding times."""
    config, algorithm, pattern, rate, seed = job
    config = copy.deepcopy(config)
    config["seed"] = seed
    requests = RequestGenerator(config, seed).generate(DURATION_S, rate, pattern)
    t0 = time.perf_counter()
    rows = Simulator(config, requests, ALGORITHMS[algorithm]()).run().rows
    s = Metrics(rows).summary()
    s.update(algorithm=algorithm, pattern=pattern, rate=rate, seed=seed,
             runtime_s=time.perf_counter() - t0)
    return {k: s[k] for k in FIELDS}


def jobs(config):
    return [(config, a, p, r, s) for p in PATTERNS for r in RATES for s in SEEDS for a in ALGORITHMS]


def run_campaign(config, out_file, processes=None):
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_file.exists():
        with open(out_file, encoding="utf-8") as f:
            done = {(r["algorithm"], r["pattern"], int(r["rate"]), int(r["seed"])) for r in csv.DictReader(f)}
    else:
        with open(out_file, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(FIELDS)
    todo = [j for j in jobs(config) if (j[1], j[2], j[3], j[4]) not in done]
    print("%d runs done, %d to go" % (len(done), len(todo)), flush=True)
    # heaviest first, so the pool stays busy at the end
    todo.sort(key=lambda j: (-j[3], j[2] != "interfloor"))
    with Pool(processes) as pool:
        for i, row in enumerate(pool.imap_unordered(run_one, todo), 1):
            with open(out_file, "a", encoding="utf-8", newline="") as f:
                csv.writer(f).writerow([round(row[k], 3) if isinstance(row[k], float) else row[k]
                                        for k in FIELDS])
            print("[%d/%d] %s %s %d/min seed %d: mean %.1f s" % (
                i, len(todo), row["algorithm"], row["pattern"], row["rate"], row["seed"],
                row["mean_total"]), flush=True)


def load(out_file):
    with open(out_file, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in FIELDS[2:]:
            r[k] = float(r[k])
    return rows


# --- paired comparison ----------------------------------------------------------------------------

METRICS = [("mean_total", "Mean total time"), ("p95_total", "p95 total time"),
           ("max_total", "Max total time"), ("mean_wait", "Mean waiting time")]


BASELINES = ["nearest", "closest", "round_robin"]


def paired(rows, metric, baseline="nearest"):
    """{(pattern, rate): [(insertion, baseline), ...]} over seeds."""
    by_key = {}
    for r in rows:
        by_key.setdefault((r["pattern"], r["rate"], r["seed"]), {})[r["algorithm"]] = r[metric]
    pairs = {}
    for (pattern, rate, _), v in sorted(by_key.items()):
        if "insertion" in v and baseline in v:
            pairs.setdefault((pattern, rate), []).append((v["insertion"], v[baseline]))
    return pairs


def compare(pairs):
    """Mean of each algorithm, mean relative improvement of insertion, its 95% CI, and wins."""
    ins = [a for a, _ in pairs]
    near = [b for _, b in pairs]
    gain = [(b - a) / b * 100 for a, b in pairs]        # % by which insertion is lower
    n = len(gain)
    mean = sum(gain) / n
    sd = math.sqrt(sum((g - mean) ** 2 for g in gain) / (n - 1)) if n > 1 else 0.0
    half = 2.262 * sd / math.sqrt(n) if n == 10 else 1.96 * sd / math.sqrt(max(n, 1))  # t(0.975, 9)
    return {"n": n, "insertion": sum(ins) / n, "nearest": sum(near) / n, "gain_pct": mean,
            "ci_pct": half, "wins": sum(a < b for a, b in pairs)}


def table(rows, metric, baseline="nearest"):
    pairs = paired(rows, metric, baseline)
    lines = ["| Pattern | Rate (/min) | Insertion | %s | Insertion better by | 95%% CI | Insertion wins |" % baseline,
             "|---|---|---|---|---|---|---|"]
    for pattern in PATTERNS:
        for rate in RATES:
            if (pattern, rate) not in pairs:
                continue
            c = compare(pairs[(pattern, rate)])
            lines.append("| %s | %d | %.1f | %.1f | %+.1f %% | ±%.1f | %d/%d |" % (
                pattern, rate, c["insertion"], c["nearest"], c["gain_pct"], c["ci_pct"], c["wins"], c["n"]))
    return "\n".join(lines)


def write_summary(runs_file, out_file):
    rows = load(runs_file)
    parts = ["# Experiment summary", "",
             "Positive = insertion is lower (better). %d runs. Times in seconds." % len(rows)]
    for metric, title in METRICS:
        parts += ["", "## " + title + " – vs. nearest", "", table(rows, metric)]
    for baseline in BASELINES[1:]:
        parts += ["", "## Mean total time – vs. " + baseline, "", table(rows, "mean_total", baseline)]
    text = "\n".join(parts) + "\n"
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(text)
    return text


# --- command line ---------------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Compare the allocation algorithms.")
    p.add_argument("command", choices=["run", "analyze", "plot"])
    p.add_argument("--config", default="contract/example.config.json")
    p.add_argument("--processes", type=int, default=None, help="parallel workers (default: all cores)")
    args = p.parse_args()

    if args.command == "run":
        with open(args.config, encoding="utf-8") as f:
            run_campaign(json.load(f), OUT, args.processes)
    elif args.command == "analyze":
        print(write_summary(OUT, "results/experiments/summary.md"))
    else:
        from analysis.plots import plot_experiments
        for path in plot_experiments(OUT, "docs/images"):
            print("wrote", path)


if __name__ == "__main__":
    main()
