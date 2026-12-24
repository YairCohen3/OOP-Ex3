"""Discrete-event building simulator (task 8), with its passengers and output log."""
import heapq
import random
from dataclasses import dataclass
from typing import Optional

from algorithm.elevator_spec import ElevatorSpec
from contract.csv_io import write_output
from contract.validator import validate_config, validate_requests, validate_response, validate_state
from simulator.sim_elevator import SimElevator


@dataclass
class Passenger:
    """One passenger during a run."""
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


EVENTS = ("ASSIGN", "PICKUP", "DROPOFF")


class EventLog:
    """The ASSIGN / PICKUP / DROPOFF rows of output.csv (contract §12)."""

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


# Events at the same time: elevator events first, so the dispatcher decides with the freshest state.
PRIORITY = {"ARRIVE": 0, "DOORS_OPEN": 0, "DOORS_CLOSED": 0, "REQUEST": 1}


class Simulator:
    def __init__(self, config, requests, dispatcher, fairness=None):
        """fairness: lambda the elevators use to order their stops. None = the dispatcher's own
        (so FairInsertionDispatcher's elevators route with the same cost it chooses with), else 0."""
        validate_config(config)
        validate_requests(config, requests)       # fail fast: check everything before running
        self.config = config
        self.dispatcher = dispatcher
        self.seed = config["seed"]
        if fairness is None:
            fairness = getattr(dispatcher, "fairness", 0.0)
        self.log = EventLog()
        self.now = 0.0
        self.events = []
        self.seq = 0
        self.elevators = {}
        for e in config["building"]["elevators"]:
            spec = ElevatorSpec.from_config(e)
            self.elevators[spec.id] = SimElevator(spec, fairness)
        self.passengers = {}
        self.attempts = {}                       # original request_id -> number of attempts so far
        self.replaced = set()                    # request_ids that were replaced by a retry
        for r in requests:
            self._add_passenger(Passenger(r["request_id"], r["time_s"], r["src"], r["dst"]))

    # --- public API --------------------------------------------------------------------------

    def run(self):
        """Run until no events are left. Returns the EventLog (output.csv rows)."""
        self.dispatcher.start(self.config)
        while self.events:
            time, _, _, kind, target, token = heapq.heappop(self.events)
            self.now = time
            if kind == "REQUEST":
                self._request(target)
            elif kind == "DOORS_CLOSED" and token != target.token:
                continue                         # superseded: boarding was extended or doors reopened
            else:
                target.handle(kind, self)
        stuck = [p.request_id for p in self.passengers.values()
                 if not p.arrived and p.request_id not in self.replaced]
        if stuck:
            raise RuntimeError("passengers never arrived: %s" % stuck)
        return self.log

    def schedule(self, time, kind, target, token=None):
        """Add an event. Order: (time, priority, insertion sequence) - fully deterministic."""
        self.seq += 1
        heapq.heappush(self.events, (time, PRIORITY[kind], self.seq, kind, target, token))

    # --- services used by SimElevator ----------------------------------------------------------

    def draw_boarding(self, spec, passenger, action):
        """Boarding or exit time of one passenger: max(mean + std * z, min) (contract §7).

        z is the passenger's own standard-normal draw, from a random stream seeded by
        (seed, request id, action). It does not depend on the order of events, so with every
        algorithm the same passenger gets the same z (and the same time in the same elevator).
        """
        z = random.Random("%s:%s:%s" % (self.seed, passenger.request_id, action)).gauss(0.0, 1.0)
        return max(spec.board_mean + spec.board_std * z, spec.board_min)

    def report(self, state):
        validate_state(state)
        self.dispatcher.on_state(state)

    def retry(self, passenger):
        """A passenger who could not board calls again with a new id: R42 -> R42.2 -> R42.3."""
        base = passenger.request_id.split(".")[0]
        attempt = self.attempts.get(base, 1) + 1
        while "%s.%d" % (base, attempt) in self.passengers:   # never reuse an existing id
            attempt += 1
        self.attempts[base] = attempt
        self.replaced.add(passenger.request_id)
        self._add_passenger(Passenger("%s.%d" % (base, attempt), self.now, passenger.src, passenger.dst))

    # --- internals ---------------------------------------------------------------------------

    def _add_passenger(self, p):
        self.passengers[p.request_id] = p
        self.schedule(p.time_s, "REQUEST", p)

    def _request(self, p):
        request = p.as_request()
        response = self.dispatcher.on_request(request)
        validate_response(self.config, request, response)
        p.elevator_id = response["elevator_id"]
        self.log.record(p, "ASSIGN", self.now, p.src)
        self.elevators[p.elevator_id].assign(p, self)
