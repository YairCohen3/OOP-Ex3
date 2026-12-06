"""Charts for docs/06-results.md (needs matplotlib)."""
from pathlib import Path

from experiments.analysis import compare, paired
from experiments.runner import PATTERNS, RATES, load

COLORS = {"insertion": "#257de0", "nearest": "#f47230"}     # validated palette, slots 1-2
LABELS = {"insertion": "Insertion", "nearest": "Nearest"}
INK, MUTED, GRID = "#1f1f1f", "#6b6b6b", "#e6e6e6"


def _style(ax):
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def plot_all(runs_file, img_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = load(runs_file)
    img_dir = Path(img_dir)
    img_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load curves: mean total time vs arrival rate, per pattern, mean ± 95% CI over seeds
    fig, axes = plt.subplots(2, 2, figsize=(9, 6.4), dpi=150, sharex=True)
    for ax, pattern in zip(axes.flat, PATTERNS):
        ends = {}
        for alg in ("insertion", "nearest"):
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
            ax.fill_between(xs, lo, hi, color=COLORS[alg], alpha=0.15, linewidth=0)
            ax.plot(xs, means, color=COLORS[alg], linewidth=2, marker="o", markersize=6,
                    label=LABELS[alg])
            ends[alg] = (xs[-1], means[-1]) if xs else None
        if all(ends.values()):                     # end labels, pushed apart so they never overlap
            top = max(ends.values(), key=lambda e: e[1])[1]
            gap = 0.07 * top
            (xi, yi), (xn, yn) = ends["insertion"], ends["nearest"]
            mid = (yi + yn) / 2
            yn_lab, yi_lab = max(yn, mid + gap / 2), min(yi, mid - gap / 2)
            ax.text(xn + 0.4, yn_lab, "Nearest %.0f s" % yn, va="center", color=INK, fontsize=8)
            ax.text(xi + 0.4, yi_lab, "Insertion %.0f s" % yi, va="center", color=INK, fontsize=8)
        ax.set_title(pattern, color=INK, fontsize=11, loc="left")
        ax.set_xlim(3, 20.5)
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
                    color=COLORS["insertion"], linewidth=2)
            ax.plot(c["gain_pct"], i, "o", color=COLORS["insertion"], markersize=6)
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
