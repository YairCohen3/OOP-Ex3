"""Transport tester.

    python -m tester run --link local
    python -m tester run --link wifi [--host 192.168.4.1] [--tcp-port 5000]
    python -m tester run --link usb  --port COM5
    python -m tester run --link ble  [--ble-name ELEVATOR]
    python -m tester report          # comparison table of all links measured so far
    python -m tester plot            # charts in docs/images (needs matplotlib)
"""
import argparse
import json
from pathlib import Path

from contract.csv_io import read_requests, write_requests
from generator.request_generator import RequestGenerator
from simulator.links import BleLink, LoopbackLink, SerialLink, TcpLink
from tester.report import load, markdown
from tester.runner import run_experiment, save

OUT = Path("results/transport")
REQUESTS = OUT / "requests.csv"


def make_link(args):
    if args.link == "local":
        return LoopbackLink()
    if args.link == "wifi":
        return TcpLink(args.host, args.tcp_port)
    if args.link == "usb":
        if not args.port:
            raise SystemExit("--port is required for usb (e.g. --port COM5)")
        return SerialLink(args.port)
    return BleLink(args.ble_name)


def main():
    p = argparse.ArgumentParser(description="Compare transports to the ESP32 (task 11).")
    sub = p.add_subparsers(dest="command", required=True)
    r = sub.add_parser("run", help="measure one link")
    r.add_argument("--link", choices=["local", "usb", "wifi", "ble"], required=True)
    r.add_argument("--config", default="contract/example.config.json")
    r.add_argument("--runs", type=int, default=3)
    r.add_argument("--host", default="192.168.4.1")
    r.add_argument("--tcp-port", type=int, default=5000)
    r.add_argument("--port", help="serial port for usb, e.g. COM5")
    r.add_argument("--ble-name", default="ELEVATOR")
    r.add_argument("--note", default="", help="free text saved with the results, e.g. distance")
    r.add_argument("--tag", default="", help="suffix for the result name, e.g. v2 -> wifi_v2")
    r.add_argument("--pattern", default="lunch", help="traffic pattern (default lunch)")
    r.add_argument("--rate", type=float, default=10, help="calls per minute (default 10)")
    r.add_argument("--duration", type=float, default=600, help="seconds (default 600)")
    sub.add_parser("report", help="print and save the comparison table")
    sub.add_parser("plot", help="charts for docs/why_wifi.md (needs matplotlib)")
    args = p.parse_args()

    if args.command == "plot":
        from tester.plots import plot_all
        for path in plot_all(OUT, "docs/images"):
            print("wrote", path)
        return

    if args.command == "report":
        table = markdown(load(OUT))
        (OUT / "report.md").write_text(table + "\n", encoding="utf-8")
        print(table)
        return

    with open(args.config, encoding="utf-8") as f:
        config = json.load(f)
    workload = (args.pattern, args.rate, args.duration)
    requests_file = REQUESTS if workload == ("lunch", 10, 600) else \
        OUT / ("requests_%s_%g_%g.csv" % workload)
    if not requests_file.exists():   # every link is measured on the very same requests
        OUT.mkdir(parents=True, exist_ok=True)
        write_requests(RequestGenerator(config).generate(args.duration, args.rate, args.pattern),
                       requests_file)
    summary, exchanges = run_experiment(make_link(args), config, read_requests(requests_file),
                                        args.runs, args.note)
    summary["workload"] = {"pattern": args.pattern, "rate": args.rate, "duration": args.duration}
    if args.tag:
        summary["link"] += "_" + args.tag
    save(summary, exchanges, OUT)
    print(markdown([summary]))
    for e in summary["errors"]:
        print("ERROR", e)


if __name__ == "__main__":
    main()
