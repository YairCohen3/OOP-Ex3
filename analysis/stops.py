"""One line per elevator stop, built from output.csv (assignment task 10).

output.csv (the class contract) has one line per passenger event. A stop is the group of PICKUP and
DROPOFF lines of one elevator on one floor, until that elevator moves to another floor.
"""
import csv

STOPS_HEADER = ["time_s", "elevator_id", "floor", "picked_up", "dropped_off"]


def stops_from_rows(rows):
    """List of stops in time order: time the doors opened, elevator, floor, who got in, who got out."""
    events = sorted((r for r in rows if r["event"] in ("PICKUP", "DROPOFF")),
                    key=lambda r: (r["time_s"], r["elevator_id"]))
    stops, current = [], {}                # current: elevator_id -> its open stop
    for r in events:
        stop = current.get(r["elevator_id"])
        if stop is None or stop["floor"] != r["floor"]:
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
