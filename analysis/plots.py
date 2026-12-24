"""Charts for the documents (needs matplotlib). Validated palette, fixed order.

    plot_experiments: docs/results.md   (python -m analysis.experiments plot)
    plot_fairness:    docs/results.md   (same command, when fairness.csv exists)
    plot_transport:   docs/why_wifi.md  (python -m esp32.tester plot)
"""
import csv
from pathlib import Path

from analysis.experiments import LAMBDAS, PATTERNS, RATES, compare, paired
from analysis.experiments import load as load_runs
from esp32.tester import load as load_links

INK, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"
ALG_COLORS = {"insertion": "#257de0", "nearest": "#f47230", "closest": "#00b894", "round_robin": "#f2a600"}
ALG_LABELS = {"insertion": "Insertion", "nearest": "Nearest", "closest": "Closest car",
              "round_robin": "Round-robin"}
LINK_COLORS = {"usb": "#257de0", "wifi_v1": "#f47230", "wifi_v2": "#00b894", "ble": "#f2a600"}
LINK_LABELS = {"usb": "USB-C", "wifi_v1": "Wi-Fi v1", "wifi_v2": "Wi-Fi v2", "ble": "BLE"}


def _style(ax, size=9):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=size)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_experiments(runs_file, img_dir):
    """Charts for docs/results.md."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = load_runs(runs_file)
    img_dir = Path(img_dir)
    img_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load curves: mean total time vs arrival rate, per pattern, mean ± 95% CI over seeds
    fig, axes = plt.subplots(2, 2, figsize=(9, 6.4), dpi=150, sharex=True)
    for ax, pattern in zip(axes.flat, PATTERNS):
        ends = {}
        for alg in ALG_COLORS:
            xs, means, lo, hi = [], [], [], []
            for rate in RATES:
                v = [r["mean_total"] for r in rows if r["pattern"] == pattern and r["rate"] == rate
                     and r["algorithm"] == alg]
                if not v:
                    continue
                m = sum(v) / len(v)
                sd = (sum((x - m) ** 2 for x in v) / max(len(v) - 1, 1)) ** 0.5
                h = 2.262 * sd / len(v) ** 0.5
                xs.append(rate), means.append(m), lo.append(m - h), hi.append(m + h)
            if not xs:
                continue
            ax.fill_between(xs, lo, hi, color=ALG_COLORS[alg], alpha=0.12, linewidth=0)
            ax.plot(xs, means, color=ALG_COLORS[alg], linewidth=2, marker="o", markersize=5,
                    label=ALG_LABELS[alg])
            ends[alg] = means[-1]
        if ends:                                    # end labels, pushed apart so they never overlap
            gap = 0.075 * max(ends.values())
            placed = []
            for alg, y in sorted(ends.items(), key=lambda kv: kv[1]):
                y_lab = max([y] + [p + gap for p in placed])
                placed.append(y_lab)
                ax.text(RATES[-1] + 0.4, y_lab, "%s %.0f s" % (ALG_LABELS[alg], y), va="center",
                        color=INK, fontsize=8)
        ax.set_title(pattern, color=INK, fontsize=11, loc="left")
        ax.set_xlim(3, 21.5)
        ax.set_ylim(0, None)
        ax.set_xticks(RATES)
        _style(ax)
    for ax in axes[1]:
        ax.set_xlabel("Arrival rate (requests / min)", color=MUTED)
    for ax in axes[:, 0]:
        ax.set_ylabel("Mean total time (s)", color=MUTED)
    axes[0, 0].legend(frameon=False, fontsize=9, loc="upper left")
    fig.suptitle("Mean total time vs. load (mean of 10 seeds, band = 95% CI)", color=INK,
                 fontsize=12, x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(img_dir / "exp_load_curves.png")
    plt.close(fig)

    # 2. Paired improvement of insertion over nearest: mean / p95 / max total time
    keys = [(p, r) for p in PATTERNS for r in RATES]
    fig, axes = plt.subplots(1, 3, figsize=(10, 5.4), dpi=150, sharey=True)
    for ax, (metric, title) in zip(axes, [("mean_total", "Mean total time"),
                                          ("p95_total", "p95 total time"),
                                          ("max_total", "Max total time")]):
        pairs = paired(rows, metric)
        for i, key in enumerate(keys):
            if key not in pairs:
                continue
            c = compare(pairs[key])
            ax.plot([c["gain_pct"] - c["ci_pct"], c["gain_pct"] + c["ci_pct"]], [i, i],
                    color=ALG_COLORS["insertion"], linewidth=2)
            ax.plot(c["gain_pct"], i, "o", color=ALG_COLORS["insertion"], markersize=6)
        ax.axvline(0, color=MUTED, linewidth=1)
        ax.set_title(title, color=INK, fontsize=11, loc="left")
        ax.set_xlabel("Insertion better by (%)", color=MUTED)
        _style(ax)
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(range(len(keys)), ["%s · %d/min" % k for k in keys])
    axes[0].invert_yaxis()
    fig.suptitle("Insertion vs. Nearest on the same requests (dot = mean of 10 paired seeds, "
                 "line = 95% CI; right of 0 = Insertion better)", color=INK, fontsize=11,
                 x=0.02, ha="left")
    fig.tight_layout()
    fig.savefig(img_dir / "exp_paired_gain.png")
    plt.close(fig)
    return [img_dir / "exp_load_curves.png", img_dir / "exp_paired_gain.png"]


def plot_fairness(fair_file, img_dir):
    """Trade-off of the lateness penalty: what the mean pays for each lambda, and what the slowest
    passenger gains (paired by scenario, against lambda = 0)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = load_runs(fair_file)
    by_key = {}
    for r in rows:
        by_key.setdefault((r["pattern"], r["rate"], r["seed"]), {})[r["algorithm"]] = r

    def change(name, metric):                       # mean % change against lambda = 0
        g = [(v[name][metric] - v["fair_0"][metric]) / v["fair_0"][metric] * 100 for v in by_key.values()]
        return sum(g) / len(g)

    xs, ys = [], []
    for lam in LAMBDAS:
        name = "fair_%g" % lam
        xs.append(change(name, "mean_total"))
        ys.append(-change(name, "max_total"))
    fig, ax = plt.subplots(figsize=(7, 4.6), dpi=150)
    color = ALG_COLORS["insertion"]
    ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=8,
            markeredgecolor="white", markeredgewidth=2)
    for i, (lam, x, y) in enumerate(zip(LAMBDAS, xs, ys)):
        label = "λ = 0 (Insertion)" if lam == 0 else "λ = %g" % lam
        if lam == 0:
            offset, ha = (10, -4), "left"
        elif i == 1:
            offset, ha = (-10, 6), "right"                  # left of the steep rise
        else:                                               # alternate above / below the flat part
            offset, ha = ((0, 12) if i % 2 == 0 else (0, -20)), "center"
        ax.annotate(label, (x, y), textcoords="offset points", xytext=offset, ha=ha,
                    color=INK, fontsize=9)
    ax.set_xlabel("Mean total time: worse by (%)", color=MUTED)
    ax.set_ylabel("Slowest passenger: better by (%)", color=MUTED)
    ax.set_xlim(-0.5, max(xs) + 2)
    ax.set_ylim(-1.5, max(ys) + 4)
    _style(ax)
    fig.suptitle("Fairness penalty: what everyone pays vs. what the slowest passenger gains\n"
                 "(mean over %d paired scenarios, against λ = 0)" % len(by_key),
                 color=INK, fontsize=11, x=0.02, ha="left")
    fig.tight_layout()
    path = Path(img_dir) / "exp_fairness.png"
    fig.savefig(path)
    plt.close(fig)
    return [path]


# --- transport ------------------------------------------------------------------------------------

def transport_only(out_dir, link):
    """Per-message transport time (RTT − device compute) for simulation messages."""
    with open(Path(out_dir) / ("%s_messages.csv" % link), encoding="utf-8") as f:
        return sorted(float(r["rtt_ms"]) - float(r["compute_ms"])
                      for r in csv.DictReader(f) if r["type"] in ("request", "state"))


def plot_transport(out_dir, img_dir):
    """Charts for docs/why_wifi.md."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    summaries = {s["link"]: s for s in load_links(out_dir) if s["link"] in LINK_COLORS}
    links = [k for k in LINK_COLORS if k in summaries]
    img_dir = Path(img_dir)
    img_dir.mkdir(parents=True, exist_ok=True)

    # 1. Transport time per message: mean bar + p95 tick
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
    for i, k in enumerate(links):
        t = transport_only(out_dir, k)
        mean, p95 = sum(t) / len(t), t[int(len(t) * 0.95) - 1]
        ax.barh(i, mean, height=0.55, color=LINK_COLORS[k])
        ax.plot([p95, p95], [i - 0.3, i + 0.3], color=INK, linewidth=2)
        ax.text(max(mean, p95) + 2, i, "mean %.1f · p95 %.1f ms" % (mean, p95), va="center",
                color=INK, fontsize=10)
    ax.set_yticks(range(len(links)), [LINK_LABELS[k] for k in links])
    ax.invert_yaxis()
    ax.set_xlabel("Transport time per message (ms) – bar = mean, tick = p95", color=MUTED)
    ax.set_xlim(0, 200)
    ax.set_title("Time spent in transmission (round trip minus device compute)", color=INK,
                 fontsize=12, loc="left")
    _style(ax, 10)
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
        ax.plot(sizes, values, color=LINK_COLORS[k], linewidth=2, marker="o", markersize=6, label=LINK_LABELS[k])
        ax.text(sizes[-1] * 1.12, values[-1], "%s %.0f ms" % (LINK_LABELS[k], values[-1]), va="center",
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
    _style(ax, 10)
    fig.tight_layout()
    fig.savefig(img_dir / "transport_echo.png")
    plt.close(fig)

    # 3. Where the round trip goes: device compute vs transport (means)
    fig, ax = plt.subplots(figsize=(7, 3.2), dpi=150)
    for i, k in enumerate(links):
        s = summaries[k]
        compute, transport = s["compute_ms"]["mean"], s["transport_ms_mean"]
        ax.barh(i, compute, height=0.55, color="#9aa0a6")
        ax.barh(i, transport, left=compute + 1.5, height=0.55, color=LINK_COLORS[k])   # 1.5 ms gap
        ax.text(compute + transport + 5, i, "%.0f compute + %.0f transport" % (compute, transport),
                va="center", color=INK, fontsize=10)
    ax.set_yticks(range(len(links)), [LINK_LABELS[k] for k in links])
    ax.invert_yaxis()
    ax.set_xlim(0, 400)
    ax.set_xlabel("Mean round trip (ms) – grey = algorithm on the ESP32, colour = transport",
                  color=MUTED)
    ax.set_title("The algorithm's computation dominates the round trip", color=INK, fontsize=12,
                 loc="left")
    _style(ax, 10)
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    fig.savefig(img_dir / "transport_breakdown.png")
    plt.close(fig)
    return [img_dir / n for n in ("transport_latency.png", "transport_echo.png", "transport_breakdown.png")]
