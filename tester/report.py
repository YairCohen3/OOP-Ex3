"""Comparison table (Markdown) from the tester's <link>.json summaries."""
import json
from pathlib import Path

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
