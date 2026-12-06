"""Command line.

    python -m analysis output.csv [more.csv ...]          metrics table (seconds)
    python -m analysis output.csv --stops stops.csv       also write one line per elevator stop
"""
import argparse
from pathlib import Path

from analysis.metrics import Metrics
from analysis.stops import stops_from_rows, write_stops
from contract.csv_io import read_output


def main():
    p = argparse.ArgumentParser(description="Metrics and comparison of output.csv files.")
    p.add_argument("outputs", nargs="+", help="one or more output.csv files")
    p.add_argument("--stops", help="write the stops of the first file to this CSV")
    args = p.parse_args()
    print(Metrics.compare({Path(f).stem: Metrics.from_csv(f) for f in args.outputs}))
    if args.stops:
        stops = stops_from_rows(read_output(args.outputs[0]))
        write_stops(stops, args.stops)
        print("wrote %d stops to %s" % (len(stops), args.stops))


if __name__ == "__main__":
    main()
