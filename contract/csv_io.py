"""Reading and writing `requests.csv` (§11) and `output.csv` (§12) exactly as in the class contract."""
import csv

REQUESTS_HEADER = ["request_id", "time_s", "src", "dst"]
OUTPUT_HEADER = REQUESTS_HEADER + ["elevator_id", "event", "floor"]


def write_requests(requests, path):
    """Write requests sorted by (time_s, request_id), UTF-8, ',' separator, '.' decimal point."""
    rows = sorted(requests, key=lambda r: (r["time_s"], r["request_id"]))
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(REQUESTS_HEADER)
        for r in rows:
            w.writerow([r["request_id"], "%.2f" % r["time_s"], r["src"], r["dst"]])


def read_requests(path):
    """Read a requests.csv into a list of Request dicts with proper types."""
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        if header != REQUESTS_HEADER:
            raise ValueError("bad requests.csv header: %s" % header)
        return [{"request_id": rid, "time_s": float(t), "src": int(s), "dst": int(d)}
                for rid, t, s, d in reader]


def write_output(rows, path):
    """Write OutputCsvRow dicts in the given (chronological) order."""
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(OUTPUT_HEADER)
        for r in rows:
            w.writerow([r["request_id"], "%.2f" % r["time_s"], r["src"], r["dst"],
                        r["elevator_id"], r["event"], r["floor"]])


def read_output(path):
    """Read an output.csv into a list of OutputCsvRow dicts with proper types."""
    with open(path, encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        if header != OUTPUT_HEADER:
            raise ValueError("bad output.csv header: %s" % header)
        return [{"request_id": rid, "time_s": float(t), "src": int(s), "dst": int(d),
                 "elevator_id": eid, "event": ev, "floor": int(fl)}
                for rid, t, s, d, eid, ev, fl in reader]
