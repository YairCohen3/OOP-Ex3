"""Command line: python -m simulator --config CONFIG --requests requests.csv --out output.csv."""
import argparse
import json

from algorithm.dispatcher import InsertionDispatcher, NearestDispatcher
from contract.csv_io import read_requests
from simulator.simulator import Simulator

ALGORITHMS = {"insertion": InsertionDispatcher, "nearest": NearestDispatcher}


def main():
    p = argparse.ArgumentParser(description="Run the elevator simulation.")
    p.add_argument("--config", required=True, help="simulation config JSON")
    p.add_argument("--requests", required=True, help="input requests.csv")
    p.add_argument("--out", required=True, help="output output.csv")
    p.add_argument("--algorithm", choices=sorted(ALGORITHMS), default="insertion")
    args = p.parse_args()

    with open(args.config, encoding="utf-8") as f:
        config = json.load(f)
    log = Simulator(config, read_requests(args.requests), ALGORITHMS[args.algorithm]()).run()
    log.write_csv(args.out)

    assign = {r["request_id"]: r["time_s"] for r in log.rows if r["event"] == "ASSIGN"}
    totals = [r["time_s"] - assign[r["request_id"]] for r in log.rows if r["event"] == "DROPOFF"]
    print("%s: %d passengers, mean total time %.1f s, max %.1f s -> %s"
          % (args.algorithm, len(totals), sum(totals) / len(totals), max(totals), args.out))


if __name__ == "__main__":
    main()
