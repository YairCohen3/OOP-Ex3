"""Command line: python -m gui --config CONFIG --output output.csv [--speed N]."""
import argparse
import json

from contract.csv_io import read_output
from gui.replay import Replay


def main():
    p = argparse.ArgumentParser(description="Replay a simulation output as an animation.")
    p.add_argument("--config", required=True, help="the config the simulation ran with")
    p.add_argument("--output", required=True, help="output.csv to replay")
    p.add_argument("--speed", type=int, default=10, help="initial playback speed (default 10x)")
    args = p.parse_args()

    with open(args.config, encoding="utf-8") as f:
        config = json.load(f)
    from gui.viewer import ReplayViewer  # imported here: tkinter is only needed for the window
    ReplayViewer(config, Replay(config, read_output(args.output)), args.speed).run()


if __name__ == "__main__":
    main()
