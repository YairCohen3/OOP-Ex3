"""Time-based request generator: config.json -> requests.csv (task 7)."""
import random

from contract.validator import floors_to_set, validate_config, validate_request

# Share of (incoming from lobby, outgoing to lobby, interfloor) trips. Our assumptions.
PATTERNS = {
    "up_peak": (0.85, 0.05, 0.10),
    "down_peak": (0.05, 0.85, 0.10),
    "lunch": (0.40, 0.40, 0.20),
    "interfloor": (0.10, 0.10, 0.80),
}
MAX_ATTEMPTS = 1000  # redraws per request before giving up (building with no valid trips)


class RequestGenerator:
    """Generates passengers with Poisson arrivals and a traffic pattern."""

    def __init__(self, config, seed=None):
        validate_config(config)
        self.config = config
        self.rng = random.Random(config["seed"] if seed is None else seed)
        self.floors = sorted(floors_to_set(config["building"]["floors"]))
        self.elevator_floors = [floors_to_set(e["floors"]) for e in config["building"]["elevators"]]
        self.lobby = self._lobby_floor()
        self.others = [f for f in self.floors if f != self.lobby]

    def _lobby_floor(self):
        lobby = self.config["building"].get("metadata", {}).get("lobby_floor")
        if lobby is not None:
            return lobby
        return 0 if 0 in self.floors else self.floors[0]

    def _served(self, src, dst):
        """Contract rule 6: src != dst and some elevator stops at both."""
        return src != dst and any(src in fl and dst in fl for fl in self.elevator_floors)

    def _draw_trip(self, pattern):
        p_in, p_out, _ = PATTERNS[pattern]
        for _ in range(MAX_ATTEMPTS):
            u = self.rng.random()
            if u < p_in:
                src, dst = self.lobby, self.rng.choice(self.others)
            elif u < p_in + p_out:
                src, dst = self.rng.choice(self.others), self.lobby
            else:
                src, dst = self.rng.choice(self.others), self.rng.choice(self.others)
            if self._served(src, dst):
                return src, dst
        raise ValueError("could not draw a valid trip; check the elevators' floors")

    def generate(self, duration_s, rate_per_min, pattern):
        """Requests with exponential inter-arrival times (Poisson process), sorted per the contract."""
        if pattern not in PATTERNS:
            raise ValueError("unknown pattern %r, expected one of %s" % (pattern, sorted(PATTERNS)))
        rate_per_s = rate_per_min / 60.0
        requests = []
        t = 0.0
        while True:
            t += self.rng.expovariate(rate_per_s)
            if t >= duration_s:
                break
            src, dst = self._draw_trip(pattern)
            requests.append({"request_id": "R%d" % (len(requests) + 1),
                             "time_s": round(t, 2), "src": src, "dst": dst})
        requests.sort(key=lambda r: (r["time_s"], r["request_id"]))
        for r in requests:
            validate_request(self.config, r)  # never emit an invalid file
        return requests
