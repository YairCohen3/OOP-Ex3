"""Command line: python -m simulator --config CONFIG --requests requests.csv --out output.csv."""
import argparse
import json
from pathlib import Path

from algorithm.dispatcher import ALGORITHMS, FairInsertionDispatcher
from analysis.metrics import stops_from_rows, write_stops
from contract.csv_io import read_requests
from simulator.simulator import Simulator


def main():
    p = argparse.ArgumentParser(description="Run the elevator simulation.")
    p.add_argument("--config", required=True, help="simulation config JSON")
    p.add_argument("--requests", required=True, help="input requests.csv")
    p.add_argument("--out", required=True, help="output output.csv")
    p.add_argument("--algorithm", choices=sorted(ALGORITHMS), default="insertion")
    p.add_argument("--fairness", type=float, help="lambda for --algorithm fair (default 0.01)")
    args = p.parse_args()

    with open(args.config, encoding="utf-8") as f:
        config = json.load(f)
    if args.algorithm == "fair" and args.fairness is not None:
        dispatcher = FairInsertionDispatcher(args.fairness)
    else:
        dispatcher = ALGORITHMS[args.algorithm]()
    log = Simulator(config, read_requests(args.requests), dispatcher).run()
    log.write_csv(args.out)
    stops_path = Path(args.out).with_name(Path(args.out).stem + "_stops.csv")
    write_stops(stops_from_rows(log.rows), stops_path)   # one line per elevator stop (task 10)

    assign = {r["request_id"]: r["time_s"] for r in log.rows if r["event"] == "ASSIGN"}
    totals = [r["time_s"] - assign[r["request_id"]] for r in log.rows if r["event"] == "DROPOFF"]
    print("%s: %d passengers, mean total time %.1f s, max %.1f s -> %s"
          % (args.algorithm, len(totals), sum(totals) / len(totals), max(totals), args.out))
    print("stops (one line per elevator stop) -> %s" % stops_path)


if __name__ == "__main__":
    main()
