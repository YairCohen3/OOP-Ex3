"""Algorithm comparison (task 12): every algorithm on the same passengers, over traffic patterns,
loads and seeds, then a paired comparison.

    python -m analysis.experiments run        # all runs -> results/experiments/runs.csv (resumable)
    python -m analysis.experiments fairness   # Insertion with lambda = 0..0.3 -> fairness.csv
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

from algorithm.dispatcher import ALGORITHMS, FairInsertionDispatcher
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
MAIN = ["insertion", "nearest", "closest", "round_robin"]

# Fairness experiment: Insertion with the lateness penalty, lambda = 0 (plain Insertion) and up.
LAMBDAS = [0, 0.01, 0.03, 0.1, 0.3]
FAIR_FIELDS = FIELDS + ["std_total", "max_ride", "away_share"]
FAIR_OUT = "results/experiments/fairness.csv"


def make_dispatcher(name):
    """'insertion', 'nearest', ... or 'fair_<lambda>'."""
    if name.startswith("fair_"):
        return FairInsertionDispatcher(float(name[5:]))
    return ALGORITHMS[name]()


def run_one(job):
    """One simulation. The seed drives both the requests and the boarding times."""
    config, algorithm, pattern, rate, seed = job
    config = copy.deepcopy(config)
    config["seed"] = seed
    requests = RequestGenerator(config, seed).generate(DURATION_S, rate, pattern)
    t0 = time.perf_counter()
    rows = Simulator(config, requests, make_dispatcher(algorithm)).run().rows
    runtime = time.perf_counter() - t0
    m = Metrics(rows)
    s = m.summary()
    s.update(m.fairness())
    s.update(algorithm=algorithm, pattern=pattern, rate=rate, seed=seed, runtime_s=runtime)
    return {k: s[k] for k in FAIR_FIELDS}


def jobs(config, algorithms=MAIN):
    return [(config, a, p, r, s) for p in PATTERNS for r in RATES for s in SEEDS for a in algorithms]


def run_campaign(config, out_file, processes=None, algorithms=MAIN, fields=FIELDS):
    out_file = Path(out_file)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_file.exists():
        with open(out_file, encoding="utf-8") as f:
            done = {(r["algorithm"], r["pattern"], int(r["rate"]), int(r["seed"])) for r in csv.DictReader(f)}
    else:
        with open(out_file, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(fields)
    todo = [j for j in jobs(config, algorithms) if (j[1], j[2], j[3], j[4]) not in done]
    print("%d runs done, %d to go" % (len(done), len(todo)), flush=True)
    # heaviest first, so the pool stays busy at the end
    todo.sort(key=lambda j: (-j[3], j[2] != "interfloor"))
    with Pool(processes) as pool:
        for i, row in enumerate(pool.imap_unordered(run_one, todo), 1):
            with open(out_file, "a", encoding="utf-8", newline="") as f:
                csv.writer(f).writerow([round(row[k], 4) if isinstance(row[k], float) else row[k]
                                        for k in fields])
            print("[%d/%d] %s %s %d/min seed %d: mean %.1f s" % (
                i, len(todo), row["algorithm"], row["pattern"], row["rate"], row["seed"],
                row["mean_total"]), flush=True)


def load(out_file):
    with open(out_file, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in r:
            if k not in ("algorithm", "pattern"):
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


FAIR_METRICS = [("mean_total", "mean total"), ("p95_total", "slowest 5 %"), ("max_total", "slowest"),
                ("std_total", "std"), ("max_ride", "longest ride"), ("away_share", "moved away")]


def fairness_tables(fair_file):
    """Change of each metric against lambda = 0, paired by scenario (positive = lower = better)."""
    rows = load(fair_file)
    by_key = {}
    for r in rows:
        by_key.setdefault((r["pattern"], r["rate"], r["seed"]), {})[r["algorithm"]] = r
    names = ["fair_%g" % lam for lam in LAMBDAS]

    def gain(name, metric, keys):
        g = [(v["fair_0"][metric] - v[name][metric]) / v["fair_0"][metric] * 100
             for k, v in by_key.items() if k in keys and v["fair_0"][metric] > 0]
        return sum(g) / len(g)

    head = "| lambda | " + " | ".join(t for _, t in FAIR_METRICS) + " |"
    sep = "|---" * (len(FAIR_METRICS) + 1) + "|"
    out = ["", "## Fairness penalty – change against lambda = 0, all %d scenarios" % len(by_key), "",
           "Positive = lower (better). Paired by scenario.", "", head, sep]
    for name in names[1:]:
        out.append("| %s | " % name[5:] + " | ".join("%+.1f %%" % gain(name, m, set(by_key))
                                                     for m, _ in FAIR_METRICS) + " |")
    zero = [v["fair_0"] for v in by_key.values()]
    out += ["", "At lambda = 0 (plain Insertion): passengers who moved away from their destination "
            "%.1f %%, longest ride %.0f s (mean over scenarios)."
            % (100 * sum(r["away_share"] for r in zero) / len(zero),
               sum(r["max_ride"] for r in zero) / len(zero))]
    for rate in RATES:
        keys = {k for k in by_key if k[1] == rate}
        out += ["", "### %d requests per minute" % rate, "", head, sep]
        for name in names[1:]:
            out.append("| %s | " % name[5:] + " | ".join("%+.1f %%" % gain(name, m, keys)
                                                         for m, _ in FAIR_METRICS) + " |")
    for lam in (0.01, 0.03):                        # per pattern and rate, with confidence
        name = "fair_%g" % lam
        for metric, title in (("max_total", "Slowest passenger"), ("mean_total", "Mean total time")):
            out += ["", "### %s – lambda %g vs. lambda 0" % (title, lam), "",
                    "| Pattern | Rate (/min) | lambda 0 | lambda %g | lower by | 95%% CI | lower in |" % lam,
                    "|---|---|---|---|---|---|---|"]
            for pattern in PATTERNS:
                for rate in RATES:
                    pairs = [(v[name][metric], v["fair_0"][metric]) for k, v in sorted(by_key.items())
                             if k[0] == pattern and k[1] == rate]
                    c = compare(pairs)
                    out.append("| %s | %d | %.1f | %.1f | %+.1f %% | ±%.1f | %d/%d |" % (
                        pattern, rate, c["nearest"], c["insertion"], c["gain_pct"], c["ci_pct"],
                        c["wins"], c["n"]))
    return out


def write_summary(runs_file, out_file):
    rows = load(runs_file)
    parts = ["# Experiment summary", "",
             "Positive = insertion is lower (better). %d runs. Times in seconds." % len(rows)]
    for metric, title in METRICS:
        parts += ["", "## " + title + " – vs. nearest", "", table(rows, metric)]
    for baseline in BASELINES[1:]:
        parts += ["", "## Mean total time – vs. " + baseline, "", table(rows, "mean_total", baseline)]
    if Path(FAIR_OUT).exists():
        parts += fairness_tables(FAIR_OUT)
    text = "\n".join(parts) + "\n"
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(text)
    return text


# --- command line ---------------------------------------------------------------------------------

def main():
    p = argparse.ArgumentParser(description="Compare the allocation algorithms.")
    p.add_argument("command", choices=["run", "fairness", "analyze", "plot"])
    p.add_argument("--config", default="contract/example.config.json")
    p.add_argument("--processes", type=int, default=None, help="parallel workers (default: all cores)")
    args = p.parse_args()

    if args.command == "run":
        with open(args.config, encoding="utf-8") as f:
            run_campaign(json.load(f), OUT, args.processes)
    elif args.command == "fairness":
        with open(args.config, encoding="utf-8") as f:
            run_campaign(json.load(f), FAIR_OUT, args.processes,
                         ["fair_%g" % lam for lam in LAMBDAS], FAIR_FIELDS)
    elif args.command == "analyze":
        print(write_summary(OUT, "results/experiments/summary.md"))
    else:
        from analysis.plots import plot_experiments, plot_fairness
        paths = plot_experiments(OUT, "docs/images")
        if Path(FAIR_OUT).exists():
            paths += plot_fairness(FAIR_OUT, "docs/images")
        for path in paths:
            print("wrote", path)


if __name__ == "__main__":
    main()
