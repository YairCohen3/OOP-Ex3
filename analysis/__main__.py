"""Command line: python -m analysis output1.csv [output2.csv ...] -> comparison table (seconds)."""
import argparse
from pathlib import Path

from analysis.metrics import Metrics


def main():
    p = argparse.ArgumentParser(description="Metrics and comparison of output.csv files.")
    p.add_argument("outputs", nargs="+", help="one or more output.csv files")
    args = p.parse_args()
    print(Metrics.compare({Path(f).stem: Metrics.from_csv(f) for f in args.outputs}))


if __name__ == "__main__":
    main()
