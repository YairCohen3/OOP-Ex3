"""The algorithm's model of one elevator. MicroPython-compatible."""
from algorithm.stop import Stop

EPSILON = 0.001  # seconds. Two costs closer than this are a tie; the first option found wins.

# Fairness: a passenger "should" arrive within ALLOW_FACTOR x their direct trip + ALLOW_S seconds
# of calling. With fairness > 0 every second beyond that costs fairness x (seconds late)^2.
ALLOW_FACTOR = 2.0
ALLOW_S = 30.0


class ElevatorPlan:
    """What the algorithm believes an elevator will do.

    Anchor: the next moment the elevator is at rest at `anchor_floor`, doors closed, ready to move,
    with `onboard` passengers inside. `stops` are the planned stops after the anchor.

    Rules:
    - If `stops` is not empty, the elevator is already committed to `stops[0]`: a new stop may not be
      inserted before it (but passengers may be merged into it).
    - If `stops` is empty the elevator is idle, so it can leave no earlier than the current time.

    `fairness` (lambda) adds a penalty for passengers who arrive much later than they should
    (see `due_time`). 0 = minimize the total time only.
    """

    def __init__(self, spec, anchor_floor, anchor_time=0.0, onboard=0, stops=None, fairness=0.0):
        self.spec = spec
        self.anchor_floor = anchor_floor
        self.anchor_time = anchor_time
        self.onboard = onboard
        self.stops = stops if stops is not None else []
        self.fairness = fairness
        lo, hi = min(spec.floors), max(spec.floors)
        # The most one new passenger can delay any stop: two detours across the whole building,
        # two full stops, and doors reopening. Stops with more slack than this cannot be late.
        self.max_shift = 2 * (2 * spec.travel_time(lo, hi) + spec.door_open + spec.board_mean
                              + spec.door_close) + spec.door_open + spec.door_close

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

    def due_time(self, request):
        """When the passenger should arrive: call + ALLOW_FACTOR x direct trip + ALLOW_S."""
        direct = self.spec.travel_time(request["src"], request["dst"])
        return request["time_s"] + ALLOW_FACTOR * direct + ALLOW_S

    def penalty(self, stops, now):
        """Sum over passengers in `stops` of (seconds later than their due time)^2; None if infeasible."""
        times = self.timeline(stops, now)
        if times is None:
            return None
        total = 0.0
        for t, stop in zip(times, stops):
            for rid in stop.dropoffs:
                late = t - stop.due.get(rid, t)
                if late > 0:
                    total += late * late
        return total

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

        Returns (delta, new_stops), where delta is the increase in the total time of all passengers
        (plus fairness x the increase in the lateness penalty), or None if the elevator does not
        serve both floors. Never modifies the plan.

        Fast version (O(n^2) per elevator, no copies): inserting a stop delays every later stop by
        the same amount (its "shift"), so the base schedule is computed once and each option costs
        a few operations: shift x number of passengers who get off after it.
        """
        rid, now = request["request_id"], request["time_s"]
        src, dst = request["src"], request["dst"]
        if not self.spec.serves(src, dst):
            return None
        sched = self._schedule(now)
        due = self.due_time(request)
        sched["new_due"] = due
        best = None
        for option in self._options(sched, src, dst, now):
            if best is None or option[0] < best[0] - EPSILON:   # ties within 1 ms: keep the first
                best = option
        if best is None:
            return None
        return best[0], self._build(best[1], rid, src, dst, due)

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

    # --- fast insertion search ----------------------------------------------------------

    def _schedule(self, now):
        """The current plan, computed once: per stop its floor, door-open and departure times and
        the load after it; plus how many passengers get off at or after each stop."""
        spec = self.spec
        t, floor, load = self.start_time(now), self.anchor_floor, self.onboard
        sched = {"start": (t, floor, load), "floor": [], "open": [], "depart": [], "load": []}
        for stop in self.stops:
            t += spec.travel_time(floor, stop.floor) + spec.door_open
            sched["open"].append(t)
            load += stop.load_change()
            sched["load"].append(load)
            t += stop.n_moving() * spec.board_mean + stop.extra_s + spec.door_close
            sched["depart"].append(t)
            sched["floor"].append(stop.floor)
            floor = stop.floor
        drops = [0] * (len(self.stops) + 1)            # drops[k] = passengers off at stops k..n-1
        for k in range(len(self.stops) - 1, -1, -1):
            drops[k] = drops[k + 1] + len(self.stops[k].dropoffs)
        sched["drops"] = drops
        if self.fairness > 0:
            # Only stops that could become late matter: due time within max_shift of their time.
            sched["due"] = [[s.due[r] for r in s.dropoffs if r in s.due] for s in self.stops]
            sched["risky"] = [k for k in range(len(self.stops)) if sched["due"][k]
                              and sched["open"][k] + self.max_shift > min(sched["due"][k])]
            sched["base_pen"] = self._penalty(sched, 0, 0.0, 0, 0.0)
        return sched

    def _penalty(self, sched, after, s1, mid, s2):
        """Lateness penalty of the planned passengers when stops [after, mid) are delayed by s1 and
        stops from mid on by s2."""
        total = 0.0
        for k in sched["risky"]:
            t = sched["open"][k] + (0.0 if k < after else s1 if k < mid else s2)
            for due in sched["due"][k]:
                if t > due:
                    total += (t - due) * (t - due)
        return total

    def _fair(self, sched, after, s1, mid, s2, open_d):
        """fairness x (increase in the lateness penalty) for one option."""
        if self.fairness <= 0:
            return 0.0
        late = open_d - sched["new_due"]
        new = late * late if late > 0 else 0.0
        return self.fairness * (self._penalty(sched, after, s1, mid, s2) + new - sched["base_pen"])

    def _before(self, sched, i):
        """(departure time, floor, load) just before original stop i."""
        if i == 0:
            return sched["start"]
        return sched["depart"][i - 1], sched["floor"][i - 1], sched["load"][i - 1]

    def _shift(self, sched, dep, floor, new_floor, next_i, new_dep):
        """Delay of original stop `next_i` when a stop on `new_floor` (leaving at `new_dep`) is put
        between the point (dep, floor) and it."""
        if next_i >= len(sched["floor"]):
            return 0.0
        nxt, tr = sched["floor"][next_i], self.spec.travel_time
        return new_dep + tr(new_floor, nxt) - (dep + tr(floor, nxt))

    def _first_full(self, sched, start):
        """First original stop from `start` that has no room for one more passenger after it."""
        for k in range(start, len(sched["load"])):
            if sched["load"][k] + 1 > self.spec.capacity:
                return k
        return len(sched["load"])

    def _options(self, sched, src, dst, now):
        """Yield (delta, recipe) for every feasible option, in the same order as a plain search:
        first a new pickup stop at each slot, then joining an existing stop on the pickup floor;
        for each, first a new drop-off stop after each point, then joining a later stop."""
        spec, n, tr = self.spec, len(self.stops), self.spec.travel_time
        one = spec.board_mean + spec.door_close           # dwell of a new stop with one passenger
        for i in range(1 if n else 0, n + 1):            # new pickup stop before original stop i
            dep, floor, load = self._before(sched, i)
            if load + 1 > spec.capacity:
                continue
            open_p = dep + tr(floor, src) + spec.door_open
            dep_p = open_p + one
            shift_p = self._shift(sched, dep, floor, src, i, dep_p)
            for option in self._dropoffs(sched, ("new", i, 0.0), i, shift_p, (dep_p, src), now, dst):
                yield option
        for k in range(n):                                # join original stop k
            if sched["floor"][k] != src or sched["load"][k] + 1 > spec.capacity:
                continue
            extra = 0.0
            if k == 0:
                closing = sched["open"][0] + self.stops[0].n_moving() * spec.board_mean + self.stops[0].extra_s
                if now > closing:                         # doors already closing: they reopen
                    extra = (now - closing) + spec.door_open
            shift_p = spec.board_mean + extra
            for option in self._dropoffs(sched, ("join", k, extra), k + 1, shift_p, None, now, dst):
                yield option

    def _dropoffs(self, sched, pickup, after, shift_p, new_stop, now, dst):
        """Drop-off options once the pickup is placed.

        after    – first original stop delayed by the pickup (by shift_p)
        new_stop – (departure, floor) of a new pickup stop, or None when joining stop after - 1
        """
        spec, n, tr = self.spec, len(sched["floor"]), self.spec.travel_time
        base = shift_p * sched["drops"][after]            # delay to passengers already planned
        full = self._first_full(sched, after)             # stops from here on have no room
        # Points the new drop-off stop can follow: (departure, floor, next original stop).
        points = [(new_stop[0], new_stop[1], after)] if new_stop else []
        first = after if new_stop else after - 1          # joining: right after the joined stop too
        for a in range(first, min(full, n)):
            points.append((sched["depart"][a] + shift_p, sched["floor"][a], a + 1))
        for dep, floor, nxt in points:                    # a new drop-off stop
            open_d = dep + tr(floor, dst) + spec.door_open
            shift_d = self._shift(sched, dep, floor, dst, nxt, open_d + spec.board_mean + spec.door_close)
            # the original stop nxt is already delayed by shift_p; shift_d is the extra delay
            fair = self._fair(sched, after, shift_p, nxt, shift_p + shift_d, open_d)
            yield base + shift_d * sched["drops"][nxt] + (open_d - now) + fair, (pickup, ("new", nxt))
        for m in range(after, min(full + 1, n)):          # join an original stop on the dst floor
            if sched["floor"][m] == dst:
                open_d = sched["open"][m] + shift_p
                fair = self._fair(sched, after, shift_p, m + 1, shift_p + spec.board_mean, open_d)
                yield (base + spec.board_mean * sched["drops"][m + 1] + (open_d - now) + fair,
                       (pickup, ("join", m)))

    def _build(self, recipe, rid, src, dst, due):
        """The new stop list for the chosen option; `due` is recorded at the drop-off stop."""
        (p_kind, p_i, extra), (d_kind, d_i) = recipe
        stops = [s.copy() for s in self.stops]
        if p_kind == "join":
            stops[p_i].pickups.append(rid)
            stops[p_i].extra_s += extra
            offset = 0
        else:
            stops.insert(p_i, Stop(src, pickups=[rid]))
            offset = 1
        if d_kind == "join":
            stops[d_i + offset].dropoffs.append(rid)
        else:
            stops.insert(d_i + offset, Stop(dst, dropoffs=[rid]))
        stops[d_i + offset].due[rid] = due
        return self._get_off_early(stops)

    @staticmethod
    def _get_off_early(stops):
        """A passenger gets off at the first stop on their floor once they are inside, as in a real
        elevator. Without this, a new stop on someone's floor (added for another passenger) would
        open the doors there while they stay in and ride on. Stop 0 is never changed: the elevator
        may already be there with its doors open."""
        picked = {}
        for k, stop in enumerate(stops):
            for rid in stop.pickups:
                picked[rid] = k
        first = {}                                    # floor -> stops on that floor, in order
        for k, stop in enumerate(stops):
            first.setdefault(stop.floor, []).append(k)
        for j, stop in enumerate(stops):
            for rid in list(stop.dropoffs):
                for k in first[stop.floor]:
                    if k >= j:
                        break
                    if k >= 1 and picked.get(rid, -1) < k:
                        stop.dropoffs.remove(rid)
                        stops[k].dropoffs.append(rid)
                        if rid in stop.due:
                            stops[k].due[rid] = stop.due.pop(rid)
                        break
        return [s for k, s in enumerate(stops) if k == 0 or s.n_moving() > 0 or s.extra_s > 0]
