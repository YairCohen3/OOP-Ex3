"""Charts for docs/why_wifi.md from the tester's results (needs matplotlib: pip install matplotlib)."""
import csv
from pathlib import Path

from tester.report import load

# Validated categorical palette (fixed order); labels are always printed next to the marks.
COLORS = {"usb": "#257de0", "wifi_v1": "#f47230", "wifi_v2": "#00b894", "ble": "#f2a600"}
LABELS = {"usb": "USB-C", "wifi_v1": "Wi-Fi v1", "wifi_v2": "Wi-Fi v2", "ble": "BLE"}
INK, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"


def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=10)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def transport_only(out_dir, link):
    """Per-message transport time (RTT − device compute) for simulation messages."""
    with open(Path(out_dir) / ("%s_messages.csv" % link), encoding="utf-8") as f:
        return sorted(float(r["rtt_ms"]) - float(r["compute_ms"])
                      for r in csv.DictReader(f) if r["type"] in ("request", "state"))


def plot_all(out_dir, img_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summaries = {s["link"]: s for s in load(out_dir) if s["link"] in COLORS}
    links = [k for k in COLORS if k in summaries]
    img_dir = Path(img_dir)
    img_dir.mkdir(parents=True, exist_ok=True)

    # 1. Transport time per message: mean bar + p95 tick
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
    for i, k in enumerate(links):
        t = transport_only(out_dir, k)
        mean, p95 = sum(t) / len(t), t[int(len(t) * 0.95) - 1]
        ax.barh(i, mean, height=0.55, color=COLORS[k])
        ax.plot([p95, p95], [i - 0.3, i + 0.3], color=INK, linewidth=2)
        ax.text(max(mean, p95) + 2, i, "mean %.1f · p95 %.1f ms" % (mean, p95), va="center",
                color=INK, fontsize=10)
    ax.set_yticks(range(len(links)), [LABELS[k] for k in links])
    ax.invert_yaxis()
    ax.set_xlabel("Transport time per message (ms) – bar = mean, tick = p95", color=MUTED)
    ax.set_xlim(0, 200)
    ax.set_title("Time spent in transmission (round trip minus device compute)", color=INK,
                 fontsize=12, loc="left")
    _style(ax)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(img_dir / "transport_latency.png")
    plt.close(fig)

    # 2. Echo round trip by payload size
    fig, ax = plt.subplots(figsize=(7, 3.6), dpi=150)
    for k in links:
        echo = summaries[k]["echo_rtt_ms"]
        sizes = sorted(int(s) for s in echo)
        values = [echo[str(s)]["mean"] for s in sizes]
        ax.plot(sizes, values, color=COLORS[k], linewidth=2, marker="o", markersize=6, label=LABELS[k])
        ax.text(sizes[-1] * 1.12, values[-1], "%s %.0f ms" % (LABELS[k], values[-1]), va="center",
                color=INK, fontsize=10)
    ax.set_xscale("log", base=2)
    ax.set_xticks(sizes, ["%d B" % s for s in sizes])
    ax.set_xlim(sizes[0] / 1.3, sizes[-1] * 3.2)
    ax.set_ylim(0, None)
    ax.set_ylabel("Round trip (ms)", color=MUTED)
    ax.set_xlabel("Message payload size", color=MUTED)
    ax.set_title("Echo round trip by message size (device does no computation)", color=INK,
                 fontsize=12, loc="left")
    ax.legend(frameon=False, fontsize=9, loc="upper left")
    _style(ax)
    fig.tight_layout()
    fig.savefig(img_dir / "transport_echo.png")
    plt.close(fig)

    # 3. Where the round trip goes: device compute vs transport (means)
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
    for i, k in enumerate(links):
        s = summaries[k]
        compute, transport = s["compute_ms"]["mean"], s["transport_ms_mean"]
        ax.barh(i, compute, height=0.55, color="#9aa0a6")
        ax.barh(i, transport, left=compute + 1.5, height=0.55, color=COLORS[k])   # 1.5 ms gap
        ax.text(compute + transport + 5, i, "%.0f compute + %.0f transport" % (compute, transport),
                va="center", color=INK, fontsize=10)
    ax.set_yticks(range(len(links)), [LABELS[k] for k in links])
    ax.invert_yaxis()
    ax.set_xlim(0, 400)
    ax.set_xlabel("Mean round trip (ms) – grey = algorithm on the ESP32, colour = transport",
                  color=MUTED)
    ax.set_title("The algorithm's computation dominates the round trip", color=INK, fontsize=12,
                 loc="left")
    _style(ax)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(img_dir / "transport_breakdown.png")
    plt.close(fig)
    return [img_dir / n for n in ("transport_latency.png", "transport_echo.png", "transport_breakdown.png")]
