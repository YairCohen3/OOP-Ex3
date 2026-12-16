"""Link tester (task 11): the same simulation over each link to the ESP32, timed and checked.

    python -m esp32.tester run --link local
    python -m esp32.tester run --link wifi [--host 192.168.4.1] [--tcp-port 5000]
    python -m esp32.tester run --link usb  --port COM5
    python -m esp32.tester run --link ble  [--ble-name ELEVATOR]
    python -m esp32.tester report          # comparison table of all links measured so far
    python -m esp32.tester plot            # charts in docs/images (needs matplotlib)

Results go to results/transport/: <link>.json (summary) and <link>_messages.csv (every message).
"""
import argparse
import json
import platform
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from algorithm.dispatcher import InsertionDispatcher
from contract.csv_io import read_requests, write_requests
from generator.request_generator import RequestGenerator
from simulator.remote import BleLink, LoopbackLink, RemoteDispatcher, SerialLink, TcpLink
from simulator.simulator import Simulator

OUT = Path("results/transport")
REQUESTS = OUT / "requests.csv"

# --- measuring ------------------------------------------------------------------------------------

ECHO_SIZES = (16, 64, 256, 1024)   # payload bytes for the message-size sweep
ECHO_REPEATS = 30


def percentile(values, q):
    ordered = sorted(values)
    return ordered[max(0, -(-len(ordered) * q // 100) - 1)]


def stats(values):
    return {"n": len(values), "mean": sum(values) / len(values), "p50": percentile(values, 50),
            "p95": percentile(values, 95), "max": max(values)}


def environment(note=""):
    """Conditions of the experiment on the PC side, so it can be reproduced."""
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                                text=True, check=True).stdout.strip()
    except Exception:
        commit = "unknown"
    return {"date": datetime.now().isoformat(timespec="seconds"), "pc": platform.platform(),
            "python": sys.version.split()[0], "git_commit": commit, "note": note}


def run_experiment(link, config, requests, runs=3, note=""):
    """Returns a summary dict and the list of all exchanges (one dict per message)."""
    reference = Simulator(config, requests, InsertionDispatcher()).run().rows   # local, no transport

    t0 = time.perf_counter()
    link.open()
    connect_s = time.perf_counter() - t0
    device = RemoteDispatcher(link).call("info", {})
    device.pop("type")
    device.pop("compute_us")

    exchanges, identical, errors = [], 0, []
    for run in range(1, runs + 1):
        dispatcher = RemoteDispatcher(link)
        try:
            rows = Simulator(config, requests, dispatcher).run().rows
            identical += rows == reference
        except Exception as e:                       # a lost or broken message ends the run
            errors.append("run %d: %s: %s" % (run, type(e).__name__, e))
        for x in dispatcher.exchanges:
            x["run"] = run
        exchanges += dispatcher.exchanges

    echo = {}
    dispatcher = RemoteDispatcher(link)
    for size in ECHO_SIZES:
        for _ in range(ECHO_REPEATS):
            dispatcher.call("echo", {"pad": "x" * size})
        echo[str(size)] = stats([x["rtt_ms"] for x in dispatcher.exchanges[-ECHO_REPEATS:]])
    for x in dispatcher.exchanges:
        x["run"] = "echo"
    exchanges += dispatcher.exchanges
    link.close()

    sim = [x for x in exchanges if x["type"] in ("request", "state")]
    rtt = [x["rtt_ms"] for x in sim]
    compute = [x["compute_ms"] for x in sim]
    summary = {
        "link": link.name,
        "environment": environment(note),
        "device": device,
        "connect_s": connect_s,
        "runs": runs,
        "identical_runs": identical,
        "errors": errors,
        "messages": len(sim),
        "rtt_ms": stats(rtt),
        "compute_ms": stats(compute),
        "transport_ms_mean": stats(rtt)["mean"] - stats(compute)["mean"],
        "messages_per_s": 1000 / stats(rtt)["mean"],
        "bytes_mean": sum(x["bytes_out"] + x["bytes_in"] for x in sim) / len(sim),
        "start_rtt_ms": [x["rtt_ms"] for x in exchanges if x["type"] == "start"],
        "echo_rtt_ms": echo,
    }
    return summary, exchanges


def save(summary, exchanges, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    name = summary["link"]
    (out_dir / ("%s.json" % name)).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with open(out_dir / ("%s_messages.csv" % name), "w", encoding="utf-8") as f:
        f.write("run,type,bytes_out,bytes_in,rtt_ms,compute_ms\n")
        for x in exchanges:
            f.write("%s,%s,%d,%d,%.3f,%.3f\n" % (x["run"], x["type"], x["bytes_out"], x["bytes_in"],
                                                 x["rtt_ms"], x["compute_ms"]))


# --- report ---------------------------------------------------------------------------------------

ORDER = ["local", "usb", "wifi", "ble"]


def load(out_dir):
    """All <link>.json summaries; tagged variants (wifi_v1, wifi_v2) are listed after their link."""
    found = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in Path(out_dir).glob("*.json")}
    rank = {k: i for i, k in enumerate(ORDER)}
    return [found[k] for k in sorted(found, key=lambda k: (rank.get(k.split("_")[0], 99), k))]


def markdown(summaries):
    lines = [
        "| Link | Correct runs | Connect (s) | RTT mean (ms) | RTT p50 | RTT p95 | RTT max | "
        "Device compute (ms) | Transport (ms) | Messages/s | Errors |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in summaries:
        r = s["rtt_ms"]
        lines.append("| %s | %d/%d | %.2f | %.2f | %.2f | %.2f | %.2f | %.3f | %.2f | %.0f | %d |" % (
            s["link"], s["identical_runs"], s["runs"], s["connect_s"], r["mean"], r["p50"], r["p95"],
            r["max"], s["compute_ms"]["mean"], s["transport_ms_mean"], s["messages_per_s"], len(s["errors"])))
    lines += ["", "Conditions:", "",
              "| Link | Date | Device | Single-precision float | PC | Commit | Note |",
              "|---|---|---|---|---|---|---|"]
    for s in summaries:
        env, dev = s.get("environment", {}), s.get("device", {})
        lines.append("| %s | %s | %s %s (%s) | %s | %s | %s | %s |" % (
            s["link"], env.get("date", ""), dev.get("implementation", ""), dev.get("version", ""),
            dev.get("machine", ""), dev.get("single_precision_float", ""), env.get("pc", ""),
            env.get("git_commit", ""), env.get("note", "")))
    sizes = sorted({int(k) for s in summaries for k in s["echo_rtt_ms"]})
    lines += ["", "Echo round trip by payload size (mean ms):", "",
              "| Link | " + " | ".join("%d B" % n for n in sizes) + " |",
              "|---|" + "---|" * len(sizes)]
    for s in summaries:
        lines.append("| %s | %s |" % (s["link"], " | ".join(
            "%.2f" % s["echo_rtt_ms"][str(n)]["mean"] if str(n) in s["echo_rtt_ms"] else "–" for n in sizes)))
    return "\n".join(lines)


# --- command line ---------------------------------------------------------------------------------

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
        from analysis.plots import plot_transport
        for path in plot_transport(OUT, "docs/images"):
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
