"""Independent check of simulator output: reads only the config, requests.csv and output.csv files.

    python -m analysis.validate            # the full sweep -> results/validation/
    python -m analysis.validate --quick    # a small sweep

It does not trust the simulator's own bookkeeping. It rebuilds every passenger and every elevator
from the output rows and checks the rules, the physics and the stops file.
"""
import argparse
import copy
import csv
import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

from algorithm.dispatcher import FairInsertionDispatcher, InsertionDispatcher
from algorithm.elevator_spec import ElevatorSpec
from analysis.metrics import percentile, stops_from_rows
from contract.csv_io import read_output, read_requests, write_output, write_requests
from contract.validator import validate_output_row
from generator.request_generator import RequestGenerator
from simulator.simulator import Simulator

EPS = 0.011            # output times have 2 decimals
OUT_DIR = Path("results/validation")
FILES_DIR = Path("validation_files")   # generated requests/output files (not committed)


# --- the checks ---------------------------------------------------------------------------------

def check(config, requests, rows):
    """Return (errors, warnings, stats). Errors break a rule; warnings are allowed but counted."""
    errors, warnings = [], []
    specs = {e["id"]: ElevatorSpec.from_config(e) for e in config["building"]["elevators"]}
    by_id = {r["request_id"]: r for r in requests}

    # 1. every row follows the contract and copies its request's columns
    for row in rows:
        try:
            validate_output_row(row)
        except Exception as e:                      # noqa: BLE001 - report any schema problem
            errors.append("bad row %s: %s" % (row["request_id"], e))
        base = by_id.get(row["request_id"].split(".")[0])
        if base is None:
            errors.append("row for unknown request %s" % row["request_id"])
        elif (row["src"], row["dst"]) != (base["src"], base["dst"]):
            errors.append("%s: src/dst changed in output" % row["request_id"])

    # 2. every passenger: one finished attempt, picked up at src, dropped at dst, in order
    attempts = {}
    for row in rows:
        attempts.setdefault(row["request_id"], {}).setdefault(row["event"], []).append(row)
    trips = {}
    for rid, req in by_id.items():
        chain = [a for a in attempts if a == rid or a.startswith(rid + ".")]
        finished = [a for a in chain if "DROPOFF" in attempts[a]]
        if len(finished) != 1:
            errors.append("%s: %d finished attempts" % (rid, len(finished)))
            continue
        ev = attempts[finished[0]]
        if any(len(v) != 1 for v in ev.values()) or set(ev) != {"ASSIGN", "PICKUP", "DROPOFF"}:
            errors.append("%s: events %s" % (rid, {k: len(v) for k, v in ev.items()}))
            continue
        a, p, d = ev["ASSIGN"][0], ev["PICKUP"][0], ev["DROPOFF"][0]
        first = min(attempts[c]["ASSIGN"][0]["time_s"] for c in chain)
        if abs(first - req["time_s"]) > EPS:
            errors.append("%s: assigned at %.2f, called at %.2f" % (rid, first, req["time_s"]))
        if p["floor"] != req["src"] or d["floor"] != req["dst"]:
            errors.append("%s: picked up at %d / dropped at %d" % (rid, p["floor"], d["floor"]))
        if not (a["elevator_id"] == p["elevator_id"] == d["elevator_id"]):
            errors.append("%s: elevator changed" % rid)
        if not (a["time_s"] <= p["time_s"] + EPS and p["time_s"] < d["time_s"]):
            errors.append("%s: times out of order" % rid)
        spec = specs[a["elevator_id"]]
        if not spec.serves(req["src"], req["dst"]):
            errors.append("%s: %s does not serve %d->%d" % (rid, spec.id, req["src"], req["dst"]))
        ride_min = spec.travel_time(req["src"], req["dst"]) + spec.door_close + spec.door_open
        if d["time_s"] - p["time_s"] < ride_min - EPS:
            errors.append("%s: ride %.2f s is faster than physics (%.2f s)"
                          % (rid, d["time_s"] - p["time_s"], ride_min))
        trips[rid] = {"call": req["time_s"], "pickup": p["time_s"], "dropoff": d["time_s"],
                      "eid": spec.id, "src": req["src"], "dst": req["dst"],
                      "direct": spec.travel_time(req["src"], req["dst"]), "retries": len(chain) - 1}

    # 3. every elevator: capacity, never in two places, moves no faster than its physics
    max_load = {}
    for eid, spec in specs.items():
        events = sorted(((r["time_s"], 0 if r["event"] == "DROPOFF" else 1, r) for r in rows
                         if r["elevator_id"] == eid and r["event"] != "ASSIGN"), key=lambda x: x[:2])
        load, peak = 0, 0
        for _, kind, _ in events:
            load += -1 if kind == 0 else 1
            peak = max(peak, load)
            if load > spec.capacity:
                errors.append("%s: %d people inside, capacity %d" % (eid, load, spec.capacity))
        if load != 0:
            errors.append("%s: %d people left inside at the end" % (eid, load))
        max_load[eid] = peak
        stops = sorted({(r["time_s"], r["floor"]) for _, _, r in events})
        t_prev, f_prev, closed = 0.0, spec.initial_floor, True
        for t, f in stops:
            if f != f_prev:
                need = (0 if closed else spec.door_close) + spec.travel_time(f_prev, f) + spec.door_open
                if t - t_prev < need - EPS:
                    errors.append("%s: %d->%d in %.2f s, needs %.2f s" % (eid, f_prev, f, t - t_prev, need))
            t_prev, f_prev, closed = t, f, False

    # 4. warnings: the assigned car opened its doors at the passenger's floor and left them
    doors = {}
    for r in rows:
        if r["event"] != "ASSIGN":
            doors.setdefault(r["elevator_id"], set()).add((r["time_s"], r["floor"]))
    missed_pickup = missed_drop = 0
    for t in trips.values():
        opens = doors.get(t["eid"], ())
        if any(t["call"] + EPS < s < t["pickup"] - EPS and f == t["src"] for s, f in opens):
            missed_pickup += 1
        if any(t["pickup"] + EPS < s < t["dropoff"] - EPS and f == t["dst"] for s, f in opens):
            missed_drop += 1
    if missed_pickup:
        warnings.append("%d passengers: their car stopped at their floor before picking them up" % missed_pickup)
    if missed_drop:
        warnings.append("%d passengers: their car stopped at their destination before dropping them" % missed_drop)

    # 5. stops file: every pickup and drop-off in exactly one stop, no stop before a call
    stops = stops_from_rows(rows)
    listed = sorted(r for s in stops for r in s["picked_up"] + s["dropped_off"])
    expected = sorted(r["request_id"] for r in rows if r["event"] in ("PICKUP", "DROPOFF"))
    if listed != expected:
        errors.append("stops file does not list every pickup and drop-off exactly once")
    calls = {r["request_id"]: r["time_s"] for r in rows if r["event"] == "ASSIGN"}
    if any(s["time_s"] < calls[r] - EPS for s in stops for r in s["picked_up"]):
        errors.append("stops file lists a passenger before their call")

    totals = [t["dropoff"] - t["call"] for t in trips.values()]
    waits = [t["pickup"] - t["call"] for t in trips.values()]
    ratios = [(t["dropoff"] - t["call"]) / t["direct"] for t in trips.values()]
    n = len(totals)
    last = max([r["time_s"] for r in requests] or [0])
    late = [t["dropoff"] - t["call"] for t in trips.values() if t["call"] >= 2 * last / 3]
    early = [t["dropoff"] - t["call"] for t in trips.values() if t["call"] < last / 3]
    stats = {
        "passengers": n,
        "mean_total": sum(totals) / n if n else 0,
        "p95_total": percentile(totals, 95) if n else 0,
        "max_total": max(totals) if n else 0,
        "mean_wait": sum(waits) / n if n else 0,
        "max_wait": max(waits) if n else 0,
        "mean_ratio": sum(ratios) / n if n else 0,       # total time / direct trip
        "max_ratio": max(ratios) if n else 0,
        "drift": (sum(late) / len(late)) / (sum(early) / len(early)) if late and early else 1.0,
        "retries": sum(t["retries"] for t in trips.values()),
        "max_load": max(max_load.values()) if max_load else 0,
        "missed_pickup": missed_pickup,
        "missed_drop": missed_drop,
        "stops": len(stops),
    }
    return errors, warnings, stats


# --- buildings ----------------------------------------------------------------------------------

def buildings(base):
    """The example building and three changed versions."""
    small = copy.deepcopy(base)
    for e in small["building"]["elevators"]:
        e["max_persons"] = 2                       # tiny cars: the capacity rule and retries matter
    three = copy.deepcopy(base)
    e3 = copy.deepcopy(three["building"]["elevators"][0])
    e3.update(id="E3", initial_floor=20)
    three["building"]["elevators"].append(e3)
    slow = copy.deepcopy(base)
    for e in slow["building"]["elevators"]:
        e["boarding_time_s"] = {"mean": 3.0, "std": 1.5, "min": 0.5}   # slow, very random boarding
    return {"example": base, "small_cars": small, "three_elevators": three, "slow_boarding": slow}


def edge_cases():
    """Hand-made request lists that are easy to get wrong."""
    lobby = 0
    cases = {
        "single": [{"request_id": "R1", "time_s": 0.0, "src": 0, "dst": 20}],
        "burst_from_lobby": [{"request_id": "R%d" % (i + 1), "time_s": 0.0, "src": lobby,
                              "dst": 1 + i % 20} for i in range(60)],
        "burst_everywhere": [{"request_id": "R%d" % (i + 1), "time_s": 5.0, "src": f,
                              "dst": (f + 7) % 23 - 2 if (f + 7) % 23 - 2 != f else 0}
                             for i, f in enumerate(range(-2, 21))],
        "basement_only_e1": [{"request_id": "R%d" % (i + 1), "time_s": 3.0 * i, "src": -2 + i % 3,
                              "dst": 5 + i % 4} for i in range(40)],
        "same_trip_repeated": [{"request_id": "R%d" % (i + 1), "time_s": 1.0 * i, "src": 3,
                                "dst": 17} for i in range(30)],
    }
    return cases


# --- the sweep ----------------------------------------------------------------------------------

def run_job(job):
    name, config, requests, algorithm = job
    dispatcher = FairInsertionDispatcher(0.01) if algorithm == "fair" else InsertionDispatcher()
    folder = FILES_DIR / name
    folder.mkdir(parents=True, exist_ok=True)
    write_requests(requests, folder / "requests.csv")
    t0 = time.perf_counter()
    rows = Simulator(config, read_requests(folder / "requests.csv"), dispatcher).run().rows
    runtime = time.perf_counter() - t0
    out = folder / ("output_%s.csv" % algorithm)
    write_output(rows, out)
    rows = read_output(out)                        # check the file, not the objects in memory
    errors, warnings, stats = check(config, read_requests(folder / "requests.csv"), rows)
    stats.update(name=name, algorithm=algorithm, runtime_s=runtime,
                 errors=len(errors), warnings=len(warnings), first_error=errors[0] if errors else "")
    return stats


def jobs(quick=False):
    with open("contract/example.config.json", encoding="utf-8") as f:
        base = json.load(f)
    patterns = ["up_peak", "down_peak", "lunch", "interfloor"]
    out = []
    for bname, config in buildings(base).items():
        main = bname == "example"
        rates = [2, 4, 8, 12, 16, 20] if main else [4, 8, 12]
        seeds = range(1, (21 if main else 6) if not quick else 3)
        for pattern in patterns:
            for rate in rates if not quick else [4, 12]:
                for seed in seeds:
                    c = copy.deepcopy(config)
                    c["seed"] = seed
                    reqs = RequestGenerator(c, seed).generate(1800, rate, pattern)
                    name = "%s/%s_%d_s%d" % (bname, pattern, rate, seed)
                    for alg in ("insertion", "fair"):
                        out.append((name, c, reqs, alg))
    for cname, reqs in edge_cases().items():
        for alg in ("insertion", "fair"):
            out.append(("edge/" + cname, base, reqs, alg))
    if not quick:
        long_cfg = copy.deepcopy(base)
        reqs = RequestGenerator(long_cfg, 7).generate(7200, 8, "lunch")          # two hours
        out += [("edge/two_hours_lunch_8", long_cfg, reqs, a) for a in ("insertion", "fair")]
        reqs = RequestGenerator(base, 9).generate(600, 30, "interfloor")         # far too busy
        out += [("edge/overload_30", base, reqs, a) for a in ("insertion", "fair")]
    return out


FIELDS = ["name", "algorithm", "passengers", "errors", "warnings", "mean_total", "p95_total",
          "max_total", "mean_wait", "max_wait", "mean_ratio", "max_ratio", "drift", "retries",
          "max_load", "missed_pickup", "missed_drop", "stops", "runtime_s", "first_error"]


def write_summary(runs_csv, out_md):
    """Markdown summary of runs.csv: per building and load, and the edge cases."""
    with open(runs_csv, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in FIELDS[2:-1]:
            r[k] = float(r[k])
    groups = {}
    for r in rows:
        building, case = r["name"].split("/")
        key = (building, "-" if building == "edge" else int(case.split("_")[-2]), r["algorithm"])
        if building == "edge":
            key = (building, case, r["algorithm"])
        groups.setdefault(key, []).append(r)
    head = ("| Building | Load (/min) | Algorithm | Runs | Passengers | Errors | Mean total | Worst total "
            "| Worst / direct | Late vs early | Retries | Missed pickups |")
    lines = ["# Validation summary", "",
             "%d runs, %d passengers, %d errors. Times in seconds; \"worst\" is the worst over all runs "
             "in the row." % (len(rows), sum(r["passengers"] for r in rows), sum(r["errors"] for r in rows)),
             "", head, "|---" * 12 + "|"]
    for key in sorted(k for k in groups if k[0] != "edge"):
        g = groups[key]
        lines.append("| %s | %s | %s | %d | %d | %d | %.1f | %.1f | %.1f | %.2f | %d | %d |" % (
            key[0], key[1], key[2], len(g), sum(r["passengers"] for r in g), sum(r["errors"] for r in g),
            sum(r["mean_total"] for r in g) / len(g), max(r["max_total"] for r in g),
            max(r["max_ratio"] for r in g), max(r["drift"] for r in g),
            sum(r["retries"] for r in g), sum(r["missed_pickup"] for r in g)))
    lines += ["", "## Edge cases", "",
              "| Case | Algorithm | Passengers | Errors | Mean total | Worst total | Retries |",
              "|---|---|---|---|---|---|---|"]
    for key in sorted(k for k in groups if k[0] == "edge"):
        r = groups[key][0]
        lines.append("| %s | %s | %d | %d | %.1f | %.1f | %d |" % (
            key[1], key[2], r["passengers"], r["errors"], r["mean_total"], r["max_total"], r["retries"]))
    text = "\n".join(lines) + "\n"
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(text)
    return text


def main():
    p = argparse.ArgumentParser(description="Check simulator output on many request files.")
    p.add_argument("--quick", action="store_true")
    p.add_argument("--processes", type=int, default=None)
    args = p.parse_args()
    todo = jobs(args.quick)
    print("%d runs" % len(todo), flush=True)
    with Pool(args.processes) as pool:
        results = list(pool.imap_unordered(run_job, todo, chunksize=4))
    results.sort(key=lambda r: (r["name"], r["algorithm"]))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_DIR / "runs.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for r in results:
            w.writerow({k: round(r[k], 3) if isinstance(r[k], float) else r[k] for k in FIELDS})
    write_summary(OUT_DIR / "runs.csv", OUT_DIR / "summary.md")
    bad = [r for r in results if r["errors"]]
    print("errors in %d of %d runs" % (len(bad), len(results)))
    for r in bad[:10]:
        print("  %s %s: %s" % (r["name"], r["algorithm"], r["first_error"]))


if __name__ == "__main__":
    main()
