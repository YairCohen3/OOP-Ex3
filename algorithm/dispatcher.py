"""Dispatcher interface and the allocation algorithms. MicroPython-compatible.

All messages are plain dicts in the exact shape of the class contract
(SimulationConfig, Request, Response, ElevatorState).
"""
from algorithm.elevator_plan import EPSILON, ElevatorPlan   # EPSILON: ties within 1 ms
from algorithm.elevator_spec import ElevatorSpec


class Dispatcher:
    """Interface implemented by every algorithm and every transport (e.g. RemoteDispatcher).

    Written without `abc` because MicroPython does not provide it.
    """

    def start(self, config):
        raise NotImplementedError

    def on_request(self, request):
        """Return a Response dict: {"request_id": ..., "elevator_id": ...}."""
        raise NotImplementedError

    def on_state(self, state):
        raise NotImplementedError


class PlanBasedDispatcher(Dispatcher):
    """Shared base: keeps one ElevatorPlan per elevator and chooses among them."""

    fairness = 0.0   # lambda of the lateness penalty in the plans (only FairInsertionDispatcher sets it)

    def start(self, config):
        self.order = []  # elevator ids in config order (used for tie-breaking)
        self.plans = {}
        for e in config["building"]["elevators"]:
            spec = ElevatorSpec.from_config(e)
            self.order.append(spec.id)
            self.plans[spec.id] = ElevatorPlan(spec, anchor_floor=spec.initial_floor,
                                               fairness=self.fairness)

    def on_state(self, state):
        self.plans[state["elevator_id"]].apply_state(state)

    def on_request(self, request):
        best_id, best_cost, best_stops = None, None, None
        for eid in self.order:
            option = self.evaluate(self.plans[eid], request)
            if option is None:
                continue
            cost, stops = option
            if best_id is None or cost < best_cost - EPSILON:
                best_id, best_cost, best_stops = eid, cost, stops
        if best_id is None:
            raise ValueError("no elevator serves request %s" % request["request_id"])
        self.plans[best_id].commit(best_stops, request["time_s"])
        return {"request_id": request["request_id"], "elevator_id": best_id}

    def evaluate(self, plan, request):
        """Return (cost, new_stops) for adding `request` to `plan`, or None if not possible."""
        raise NotImplementedError


class InsertionDispatcher(PlanBasedDispatcher):
    """Greedy marginal-cost insertion (docs/allocation-method.md)."""

    def evaluate(self, plan, request):
        return plan.best_insertion(request)


class FairInsertionDispatcher(InsertionDispatcher):
    """Insertion with a penalty for passengers who would arrive much later than they should:
    cost = added total time + fairness x added (seconds late)^2 (docs/allocation-method.md)."""

    def __init__(self, fairness=0.01):   # 0.01: best trade-off in our experiment (docs/results.md)
        self.fairness = fairness


class NearestDispatcher(PlanBasedDispatcher):
    """Baseline: the elevator that picks the new passenger up first.

    Elevators order their own stops with the insertion routine (the simulator does the same), so
    this baseline differs from InsertionDispatcher only in what it minimizes: the new passenger's
    waiting time, ignoring the delay caused to everyone else.
    """

    def evaluate(self, plan, request):
        option = plan.best_insertion(request)
        if option is None:
            return None
        _, stops = option
        times = plan.timeline(stops, request["time_s"])
        rid = request["request_id"]
        for t, stop in zip(times, stops):
            if rid in stop.pickups:
                return t, stops  # door-open time at the pickup


class ClosestCarDispatcher(PlanBasedDispatcher):
    """Classic baseline: the elevator whose next stop (or standing floor) is the fewest floors from
    the caller. It ignores how much work the elevator already has."""

    def evaluate(self, plan, request):
        option = plan.best_insertion(request)    # how the elevator itself will order its stops
        if option is None:
            return None
        return abs(plan.anchor_floor - request["src"]), option[1]


class RoundRobinDispatcher(PlanBasedDispatcher):
    """Classic baseline: eligible elevators take turns, whatever their state."""

    def start(self, config):
        PlanBasedDispatcher.start(self, config)
        self.turn = 0                            # index in self.order of the next elevator's turn

    def evaluate(self, plan, request):
        option = plan.best_insertion(request)
        if option is None:
            return None
        distance = (self.order.index(plan.spec.id) - self.turn) % len(self.order)
        return distance, option[1]               # 0 = its turn, 1 = next, ...

    def on_request(self, request):
        response = PlanBasedDispatcher.on_request(self, request)
        self.turn = (self.order.index(response["elevator_id"]) + 1) % len(self.order)
        return response


# Names used on the command line (simulator, experiments).
ALGORITHMS = {"insertion": InsertionDispatcher, "fair": FairInsertionDispatcher,
              "nearest": NearestDispatcher,
              "closest": ClosestCarDispatcher, "round_robin": RoundRobinDispatcher}
