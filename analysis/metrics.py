"""Metrics from any contract-compliant output.csv (ours or another group's)."""
import math

from contract.csv_io import read_output


def percentile(values, q):
    """Nearest-rank percentile: the smallest value with at least q% of the values at or below it."""
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


class Metrics:
    """Per-passenger times, with retried requests (R42.2, R42.3...) linked to the original call."""

    def __init__(self, rows):
        attempts = {}
        for r in rows:
            attempts.setdefault(r["request_id"], {})[r["event"]] = r
        self.passengers = {}   # original request_id -> {"assign", "pickup", "dropoff", "elevator_id"}
        self.retries = 0       # attempts that ended with ASSIGN only and were retried
        self.unfinished = []   # original ids that never arrived
        for rid, ev in attempts.items():
            base = rid.split(".")[0]
            p = self.passengers.setdefault(base, {"assign": None, "pickup": None, "dropoff": None,
                                                  "elevator_id": None})
            a = ev["ASSIGN"]["time_s"]
            if p["assign"] is None or a < p["assign"]:
                p["assign"] = a                      # the real wait starts at the first call
            if "DROPOFF" in ev:
                p["pickup"] = ev["PICKUP"]["time_s"]
                p["dropoff"] = ev["DROPOFF"]["time_s"]
                p["elevator_id"] = ev["DROPOFF"]["elevator_id"]
            else:
                self.retries += 1
        for base, p in list(self.passengers.items()):
            if p["dropoff"] is None:
                self.unfinished.append(base)
                del self.passengers[base]
        self.retries -= len(self.unfinished)

    @staticmethod
    def from_csv(path):
        return Metrics(read_output(path))

    def totals(self):
        return [p["dropoff"] - p["assign"] for p in self.passengers.values()]

    def waits(self):
        return [p["pickup"] - p["assign"] for p in self.passengers.values()]

    def summary(self):
        total, wait = self.totals(), self.waits()
        n = len(total)
        if n == 0:                                   # nothing arrived: report counts only
            return {"passengers": 0, "mean_total": None, "p95_total": None, "max_total": None,
                    "mean_wait": None, "max_wait": None, "retries": self.retries,
                    "unfinished": len(self.unfinished)}
        return {
            "passengers": n,
            "mean_total": sum(total) / n,
            "p95_total": percentile(total, 95),
            "max_total": max(total),
            "mean_wait": sum(wait) / n,
            "max_wait": max(wait),
            "retries": self.retries,
            "unfinished": len(self.unfinished),
        }

    @staticmethod
    def compare(runs):
        """runs: {name: Metrics}. Returns a text table, one row per run."""
        cols = ["passengers", "mean_total", "p95_total", "max_total", "mean_wait", "max_wait",
                "retries", "unfinished"]
        width = max([len(n) for n in runs] + [3])
        lines = ["%-*s  %s" % (width, "run", "  ".join("%10s" % c for c in cols))]
        for name, m in runs.items():
            s = m.summary()
            cells = [("%10s" % "-") if s[c] is None else ("%10d" % s[c]) if isinstance(s[c], int)
                     else ("%10.1f" % s[c]) for c in cols]
            lines.append("%-*s  %s" % (width, name, "  ".join(cells)))
        return "\n".join(lines)
