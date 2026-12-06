"""Transport experiment: the same simulation over each link, measured and checked for correctness."""
import json
import platform
import subprocess
import sys
import time
from datetime import datetime

from algorithm.dispatcher import InsertionDispatcher
from simulator.remote_dispatcher import RemoteDispatcher
from simulator.simulator import Simulator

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
