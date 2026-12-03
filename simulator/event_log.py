"""Records the ASSIGN / PICKUP / DROPOFF rows of output.csv (contract §12)."""
from contract.csv_io import write_output

EVENTS = ("ASSIGN", "PICKUP", "DROPOFF")


class EventLog:
    def __init__(self):
        self.rows = []

    def record(self, passenger, event, time_s, floor):
        """Append one row. The simulator calls this in time order, so rows stay chronological."""
        if event not in EVENTS:
            raise ValueError("unknown event %r" % event)
        self.rows.append({
            "request_id": passenger.request_id, "time_s": time_s,
            "src": passenger.src, "dst": passenger.dst,
            "elevator_id": passenger.elevator_id, "event": event, "floor": floor,
        })

    def write_csv(self, path):
        write_output(self.rows, path)
