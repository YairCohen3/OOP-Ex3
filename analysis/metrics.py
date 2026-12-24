"""Metrics from any contract-compliant output.csv (ours or another group's), and the list of
elevator stops (task 10: one line per stop).
"""
import csv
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
        self.rows = rows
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

    def fairness(self):
        """How unequal the trips are: standard deviation of the total time, the longest ride in the
        car, and the share of passengers whose elevator moved away from their destination while
        they were inside."""
        total = self.totals()
        n = len(total)
        if n == 0:
            return {"std_total": None, "max_ride": None, "away_share": None}
        mean = sum(total) / n
        floors = {}                                   # elevator -> [(time, floor)] of its stops
        for r in self.rows:
            if r["event"] in ("PICKUP", "DROPOFF"):
                floors.setdefault(r["elevator_id"], set()).add((r["time_s"], r["floor"]))
        floors = {e: sorted(v) for e, v in floors.items()}
        events = {}
        for r in self.rows:
            if r["event"] in ("PICKUP", "DROPOFF"):
                events.setdefault(r["request_id"], {})[r["event"]] = r
        away = 0
        for ev in events.values():
            if "PICKUP" not in ev or "DROPOFF" not in ev:
                continue
            p, d = ev["PICKUP"], ev["DROPOFF"]
            route = [f for t, f in floors[p["elevator_id"]] if p["time_s"] <= t <= d["time_s"]]
            if any(abs(b - d["dst"]) > abs(a - d["dst"]) for a, b in zip(route, route[1:])):
                away += 1
        return {
            "std_total": math.sqrt(sum((t - mean) ** 2 for t in total) / n),
            "max_ride": max(p["dropoff"] - p["pickup"] for p in self.passengers.values()),
            "away_share": away / len(events),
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


# --- one line per stop (task 10) ------------------------------------------------------------------
# output.csv has one line per passenger event. A stop is the group of PICKUP and DROPOFF lines with
# the same elevator, floor and time (task 10). Someone who boards later through open or reopened
# doors gets their own line, so no stop is listed before the call of a passenger in it.

STOPS_HEADER = ["time_s", "elevator_id", "floor", "picked_up", "dropped_off"]


def stops_from_rows(rows):
    """List of stops in time order: time the doors opened, elevator, floor, who got in, who got out."""
    events = sorted((r for r in rows if r["event"] in ("PICKUP", "DROPOFF")),
                    key=lambda r: (r["time_s"], r["elevator_id"]))
    stops, current = [], {}                # current: elevator_id -> its open stop
    for r in events:
        stop = current.get(r["elevator_id"])
        if stop is None or (stop["floor"], stop["time_s"]) != (r["floor"], r["time_s"]):
            stop = {"time_s": r["time_s"], "elevator_id": r["elevator_id"], "floor": r["floor"],
                    "picked_up": [], "dropped_off": []}
            current[r["elevator_id"]] = stop
            stops.append(stop)
        key = "picked_up" if r["event"] == "PICKUP" else "dropped_off"
        stop[key].append(r["request_id"])
    return stops


def write_stops(stops, path):
    """CSV with ';' between request ids inside a cell."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(STOPS_HEADER)
        for s in stops:
            w.writerow(["%.2f" % s["time_s"], s["elevator_id"], s["floor"],
                        ";".join(s["picked_up"]), ";".join(s["dropped_off"])])
