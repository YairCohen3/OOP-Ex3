"""Dispatcher interface and the allocation algorithms. MicroPython-compatible.

All messages are plain dicts in the exact shape of the class contract
(SimulationConfig, Request, Response, ElevatorState).
"""
from algorithm.elevator_plan import ElevatorPlan
from algorithm.elevator_spec import ElevatorSpec
from algorithm.stop import Stop

EPSILON = 0.001  # seconds. Two costs closer than this are a tie; the earlier elevator in config wins.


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

    def start(self, config):
        self.order = []  # elevator ids in config order (used for tie-breaking)
        self.plans = {}
        for e in config["building"]["elevators"]:
            spec = ElevatorSpec.from_config(e)
            self.order.append(spec.id)
            self.plans[spec.id] = ElevatorPlan(spec, anchor_floor=spec.initial_floor)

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
    """Greedy marginal-cost insertion (docs/04-allocation-method.md)."""

    def evaluate(self, plan, request):
        return plan.best_insertion(request)


class NearestDispatcher(PlanBasedDispatcher):
    """Baseline: the elevator that picks the passenger up first, stops appended to its queue."""

    def evaluate(self, plan, request):
        if not plan.spec.serves(request["src"], request["dst"]):
            return None
        rid = request["request_id"]
        stops = [s.copy() for s in plan.stops]
        stops.append(Stop(request["src"], pickups=[rid]))
        stops.append(Stop(request["dst"], dropoffs=[rid]))
        times = plan.timeline(stops, request["time_s"])
        if times is None:
            return None
        return times[-2], stops  # door-open time at the pickup
