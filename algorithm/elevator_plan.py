"""The algorithm's model of one elevator. MicroPython-compatible."""
from algorithm.stop import Stop

EPSILON = 0.001  # seconds. Two costs closer than this are a tie; the first option found wins.


class ElevatorPlan:
    """What the algorithm believes an elevator will do.

    Anchor: the next moment the elevator is at rest at `anchor_floor`, doors closed, ready to move,
    with `onboard` passengers inside. `stops` are the planned stops after the anchor.

    Rules:
    - If `stops` is not empty, the elevator is already committed to `stops[0]`: a new stop may not be
      inserted before it (but passengers may be merged into it).
    - If `stops` is empty the elevator is idle, so it can leave no earlier than the current time.
    """

    def __init__(self, spec, anchor_floor, anchor_time=0.0, onboard=0, stops=None):
        self.spec = spec
        self.anchor_floor = anchor_floor
        self.anchor_time = anchor_time
        self.onboard = onboard
        self.stops = stops if stops is not None else []

    def start_time(self, now):
        """When the plan starts: an idle elevator cannot leave in the past."""
        if self.stops:
            return self.anchor_time
        return max(self.anchor_time, now)

    def timeline(self, stops, now):
        """Door-open time at each stop, or None if the capacity is exceeded anywhere."""
        spec = self.spec
        t = self.start_time(now)
        floor = self.anchor_floor
        load = self.onboard
        times = []
        for stop in stops:
            t += spec.travel_time(floor, stop.floor) + spec.door_open
            times.append(t)
            load += stop.load_change()
            if load > spec.capacity:
                return None
            t += stop.n_moving() * spec.board_mean + stop.extra_s + spec.door_close
            floor = stop.floor
        return times

    def cost(self, stops, now):
        """Sum over all passengers in `stops` of (predicted drop-off time - now); None if infeasible.

        Measured from `now` so the numbers stay small: on the ESP32 floats have ~7 digits, and an
        absolute sum after 30 minutes (~40 000 s) would lose millisecond precision.
        """
        times = self.timeline(stops, now)
        if times is None:
            return None
        total = 0.0
        for t, stop in zip(times, stops):
            total += (t - now) * len(stop.dropoffs)
        return total

    def best_insertion(self, request):
        """Cheapest feasible way to add `request` to this plan.

        Returns (delta, new_stops), where delta is the increase in the total time of all passengers,
        or None if the elevator does not serve both floors. Never modifies the plan.
        """
        rid, now = request["request_id"], request["time_s"]
        src, dst = request["src"], request["dst"]
        if not self.spec.serves(src, dst):
            return None

        base = self.cost(self.stops, now)
        best = None
        for after_pickup, p in self._pickup_options(rid, src, now):
            for candidate in self._dropoff_options(after_pickup, p, rid, dst):
                c = self.cost(candidate, now)
                if c is None:
                    continue
                delta = c - base          # = the new passenger's (D - t) + delay to the others
                if best is None or delta < best[0] - EPSILON:
                    best = (delta, candidate)
        return best

    def commit(self, stops, now):
        """Adopt `stops` as the plan (the dispatcher chose this elevator)."""
        self.anchor_time = self.start_time(now)
        self.stops = stops

    def apply_state(self, state):
        """Correct the model from an ElevatorState sent when the doors finished closing.

        1. The stop just finished is removed; the anchor moves to the reported floor and real time.
        2. The reported `queue` is the truth: planned stops that the elevator no longer has
           (e.g. a passenger who could not board) are dropped.
        3. A `persons` sensor reading overrides the computed load.
        """
        if self.stops and self.stops[0].floor == state["floor"]:
            done = self.stops.pop(0)
            self.onboard += done.load_change()
        self.anchor_floor = state["floor"]
        self.anchor_time = state["time_s"]
        self.stops = self._keep_reported(self.stops, state["queue"])
        if "persons" in state:
            self.onboard = state["persons"]

    @staticmethod
    def _keep_reported(stops, queue):
        """Keep the planned stops that appear, in order, in the reported queue."""
        kept, i = [], 0
        for stop in stops:
            if i < len(queue) and stop.floor == queue[i]:
                kept.append(stop)
                i += 1
        return kept

    def queue(self):
        """Planned stop floors, in contract format."""
        return [s.floor for s in self.stops]

    # --- candidate generation -------------------------------------------------------------

    def _copy_stops(self, stops):
        return [s.copy() for s in stops]

    def _closing_starts(self, now):
        """Predicted moment the doors start closing at stops[0]."""
        stop = self.stops[0]
        opened = self.timeline(self.stops[:1], now)[0]
        return opened + stop.n_moving() * self.spec.board_mean + stop.extra_s

    def _pickup_options(self, rid, floor, now):
        """Yield (stops, index of the pickup stop) for every way to add the pickup."""
        n = len(self.stops)
        first_slot = 1 if n else 0          # never insert a new stop before the committed stops[0]
        for i in range(first_slot, n + 1):  # a new stop at slot i
            stops = self._copy_stops(self.stops)
            stops.insert(i, Stop(floor, pickups=[rid]))
            yield stops, i
        for k in range(n):                  # merge into an existing stop at the same floor
            if self.stops[k].floor == floor:
                stops = self._copy_stops(self.stops)
                stops[k].pickups.append(rid)
                if k == 0:
                    closing = self._closing_starts(now)
                    if now > closing:  # doors already closing: they reopen (as the simulator does)
                        stops[0].extra_s += (now - closing) + self.spec.door_open
                yield stops, k

    def _dropoff_options(self, stops, p, rid, floor):
        """Yield every way to add the drop-off after pickup index `p`."""
        for j in range(p + 1, len(stops) + 1):  # a new stop after the pickup
            candidate = self._copy_stops(stops)
            candidate.insert(j, Stop(floor, dropoffs=[rid]))
            yield candidate
        for k in range(p + 1, len(stops)):      # merge into a later stop at the same floor
            if stops[k].floor == floor:
                candidate = self._copy_stops(stops)
                candidate[k].dropoffs.append(rid)
                yield candidate
