"""Command line: python -m generator --config CONFIG --out requests.csv [options]."""
import argparse
import json

from contract.csv_io import write_requests
from generator.request_generator import PATTERNS, RequestGenerator


def main():
    p = argparse.ArgumentParser(description="Generate a time-based requests.csv from a config.")
    p.add_argument("--config", required=True, help="simulation config JSON")
    p.add_argument("--out", required=True, help="output requests.csv")
    p.add_argument("--duration", type=float, default=3600, help="seconds (default 3600)")
    p.add_argument("--rate", type=float, default=10, help="mean requests per minute (default 10)")
    p.add_argument("--pattern", choices=sorted(PATTERNS), default="up_peak")
    p.add_argument("--seed", type=int, help="override the config's seed")
    args = p.parse_args()

    with open(args.config, encoding="utf-8") as f:
        config = json.load(f)
    requests = RequestGenerator(config, args.seed).generate(args.duration, args.rate, args.pattern)
    write_requests(requests, args.out)
    print("wrote %d requests to %s" % (len(requests), args.out))


if __name__ == "__main__":
    main()
