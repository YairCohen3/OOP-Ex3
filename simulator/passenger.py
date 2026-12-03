"""One passenger during a simulation run."""
from dataclasses import dataclass
from typing import Optional


@dataclass
class Passenger:
    request_id: str
    time_s: float
    src: int
    dst: int
    elevator_id: Optional[str] = None
    pickup_time: Optional[float] = None
    dropoff_time: Optional[float] = None

    @property
    def arrived(self):
        return self.dropoff_time is not None

    def total_time(self):
        """DROPOFF − ASSIGN, the metric the algorithm minimizes."""
        return self.dropoff_time - self.time_s

    def as_request(self):
        """The contract Request for this passenger."""
        return {"request_id": self.request_id, "time_s": self.time_s, "src": self.src, "dst": self.dst}
