"""Paired comparison: for each (pattern, rate, seed) both algorithms ran on the same requests."""
import math

from experiments.runner import PATTERNS, RATES, load

METRICS = [("mean_total", "Mean total time"), ("p95_total", "p95 total time"),
           ("max_total", "Max total time"), ("mean_wait", "Mean waiting time")]


BASELINES = ["nearest", "closest", "round_robin"]


def paired(rows, metric, baseline="nearest"):
    """{(pattern, rate): [(insertion, baseline), ...]} over seeds."""
    by_key = {}
    for r in rows:
        by_key.setdefault((r["pattern"], r["rate"], r["seed"]), {})[r["algorithm"]] = r[metric]
    pairs = {}
    for (pattern, rate, _), v in sorted(by_key.items()):
        if "insertion" in v and baseline in v:
            pairs.setdefault((pattern, rate), []).append((v["insertion"], v[baseline]))
    return pairs


def compare(pairs):
    """Mean of each algorithm, mean relative improvement of insertion, its 95% CI, and wins."""
    ins = [a for a, _ in pairs]
    near = [b for _, b in pairs]
    gain = [(b - a) / b * 100 for a, b in pairs]        # % by which insertion is lower
    n = len(gain)
    mean = sum(gain) / n
    sd = math.sqrt(sum((g - mean) ** 2 for g in gain) / (n - 1)) if n > 1 else 0.0
    half = 2.262 * sd / math.sqrt(n) if n == 10 else 1.96 * sd / math.sqrt(max(n, 1))  # t(0.975, 9)
    return {"n": n, "insertion": sum(ins) / n, "nearest": sum(near) / n, "gain_pct": mean,
            "ci_pct": half, "wins": sum(a < b for a, b in pairs)}


def table(rows, metric, baseline="nearest"):
    pairs = paired(rows, metric, baseline)
    lines = ["| Pattern | Rate (/min) | Insertion | %s | Insertion better by | 95%% CI | Insertion wins |" % baseline,
             "|---|---|---|---|---|---|---|"]
    for pattern in PATTERNS:
        for rate in RATES:
            if (pattern, rate) not in pairs:
                continue
            c = compare(pairs[(pattern, rate)])
            lines.append("| %s | %d | %.1f | %.1f | %+.1f %% | ±%.1f | %d/%d |" % (
                pattern, rate, c["insertion"], c["nearest"], c["gain_pct"], c["ci_pct"], c["wins"], c["n"]))
    return "\n".join(lines)


def write_summary(runs_file, out_file):
    rows = load(runs_file)
    parts = ["# Experiment summary", "",
             "Positive = insertion is lower (better). %d runs. Times in seconds." % len(rows)]
    for metric, title in METRICS:
        parts += ["", "## " + title + " – vs. nearest", "", table(rows, metric)]
    for baseline in BASELINES[1:]:
        parts += ["", "## Mean total time – vs. " + baseline, "", table(rows, "mean_total", baseline)]
    text = "\n".join(parts) + "\n"
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(text)
    return text
