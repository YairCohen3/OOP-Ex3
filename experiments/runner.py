"""Algorithm comparison (task 12): every algorithm on the same requests, over patterns, loads, seeds.

One row per run in results/experiments/runs.csv. Runs already in the file are skipped, so an
interrupted campaign continues where it stopped.
"""
import copy
import csv
import time
from multiprocessing import Pool
from pathlib import Path

from algorithm.dispatcher import (ClosestCarDispatcher, InsertionDispatcher, NearestDispatcher,
                                  RoundRobinDispatcher)
from analysis.metrics import Metrics
from generator.request_generator import RequestGenerator
from simulator.simulator import Simulator

ALGORITHMS = {"insertion": InsertionDispatcher, "nearest": NearestDispatcher,
              "closest": ClosestCarDispatcher, "round_robin": RoundRobinDispatcher}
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
