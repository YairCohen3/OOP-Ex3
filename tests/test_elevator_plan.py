import json

import pytest

from algorithm.elevator_plan import ElevatorPlan
from algorithm.elevator_spec import ElevatorSpec
from algorithm.stop import Stop
from contract.validator import CONTRACT_DIR


@pytest.fixture
def specs():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        config = json.load(f)
    return {e["id"]: ElevatorSpec.from_config(e) for e in config["building"]["elevators"]}


def idle_plan(spec):
    return ElevatorPlan(spec, anchor_floor=spec.initial_floor)


def req(rid, t, src, dst):
    return {"request_id": rid, "time_s": t, "src": src, "dst": dst}


R1 = req("R1", 0.0, 0, 15)
R2 = req("R2", 0.5, 0, 15)


def test_empty_timeline(specs):
    assert idle_plan(specs["E1"]).timeline([], 0.0) == []


# --- worked example, docs/allocation-method.md, worked example ---------------------------------------

def test_r1_delta_per_elevator(specs):
    d1, _ = idle_plan(specs["E1"]).best_insertion(R1)
    d2, _ = idle_plan(specs["E2"]).best_insertion(R1)
    assert d1 == pytest.approx(29.12, abs=0.01)
    assert d2 == pytest.approx(33.63, abs=0.01)


def test_r2_merges_into_existing_stops(specs):
    plan = idle_plan(specs["E1"])
    _, stops = plan.best_insertion(R1)
    plan.commit(stops, R1["time_s"])

    delta, stops = plan.best_insertion(R2)
    assert delta == pytest.approx(31.02, abs=0.01)
    assert [s.floor for s in stops] == [0, 15]          # no new stops
    assert stops[0].pickups == ["R1", "R2"]
    assert stops[1].dropoffs == ["R1", "R2"]


def test_best_insertion_does_not_modify_plan(specs):
    plan = idle_plan(specs["E1"])
    _, stops = plan.best_insertion(R1)
    plan.commit(stops, 0.0)
    plan.best_insertion(R2)
    assert plan.stops[0].pickups == ["R1"]
    assert plan.stops[1].dropoffs == ["R1"]


# --- rules -------------------------------------------------------------------------------------

def test_not_served_returns_none(specs):
    assert idle_plan(specs["E2"]).best_insertion(req("R1", 0, 0, 5)) is None


def test_idle_elevator_cannot_leave_in_the_past(specs):
    # Same trip as R1, but requested at t=100: total time must equal the t=0 case
    late = req("R9", 100.0, 0, 15)
    delta, _ = idle_plan(specs["E2"]).best_insertion(late)
    assert delta == pytest.approx(33.63, abs=0.01)


def test_no_new_stop_before_committed_first_stop(specs):
    # E1 is heading from 0 to 10; a request 5 -> 7 must be inserted after floor 10
    plan = ElevatorPlan(specs["E1"], anchor_floor=0, stops=[Stop(10, dropoffs=["R1"])], onboard=1)
    _, stops = plan.best_insertion(req("R2", 1.0, 5, 7))
    assert stops[0].floor == 10


def test_capacity_forces_pickup_after_dropoff(specs):
    spec = specs["E1"]
    spec.capacity = 1
    plan = idle_plan(spec)
    _, stops = plan.best_insertion(R1)
    plan.commit(stops, 0.0)
    _, stops = plan.best_insertion(R2)
    # R2 cannot share the car with R1: it is picked up only after R1 is dropped at 15
    assert [s.floor for s in stops] == [0, 15, 0, 15]
    assert plan.timeline(stops, 0.5) is not None


def test_timeline_reports_capacity_violation(specs):
    spec = specs["E1"]
    spec.capacity = 1
    plan = idle_plan(spec)
    assert plan.timeline([Stop(0, pickups=["R1", "R2"]), Stop(5, dropoffs=["R1", "R2"])], 0.0) is None


def test_apply_state_moves_anchor_and_drops_finished_stop(specs):
    plan = idle_plan(specs["E1"])
    _, stops = plan.best_insertion(R1)
    plan.commit(stops, 0.0)
    plan.apply_state({"elevator_id": "E1", "time_s": 6.1, "floor": 0, "queue": [15]})
    assert plan.anchor_floor == 0 and plan.anchor_time == 6.1
    assert plan.queue() == [15]
    assert plan.onboard == 1


def test_apply_state_trusts_sensor(specs):
    plan = ElevatorPlan(specs["E1"], anchor_floor=0, stops=[Stop(0, pickups=["R1"])])
    plan.apply_state({"elevator_id": "E1", "time_s": 5.0, "floor": 0, "queue": [], "persons": 0})
    assert plan.onboard == 0


def test_apply_state_drops_stops_missing_from_reported_queue(specs):
    # The plan expects stops at 5 and 9, but the elevator reports only 9 (e.g. a passenger could not board)
    plan = ElevatorPlan(specs["E1"], anchor_floor=0,
                        stops=[Stop(0, pickups=["R1"]), Stop(5, dropoffs=["X"]), Stop(9, dropoffs=["R1"])])
    plan.apply_state({"elevator_id": "E1", "time_s": 5.0, "floor": 0, "queue": [9]})
    assert plan.queue() == [9]


class TwoOptionPlan(ElevatorPlan):
    """Test double: two candidate routes with preset costs (0 for the current plan)."""

    def __init__(self, spec, costs):
        super().__init__(spec, anchor_floor=0)
        self.costs = iter([0.0] + costs)

    def cost(self, stops, now):
        return next(self.costs)

    def _pickup_options(self, rid, floor, now):
        yield ["first"], 0
        yield ["second"], 0

    def _dropoff_options(self, stops, p, rid, floor):
        yield stops


def test_route_choice_ignores_differences_below_epsilon(specs):
    """Routes whose costs differ by less than EPSILON are a tie and the first one found is kept,
    so single-precision rounding on the ESP32 cannot change the route."""
    from algorithm.elevator_plan import EPSILON
    plan = TwoOptionPlan(specs["E1"], [10.0, 10.0 - EPSILON / 2])
    assert plan.best_insertion(req("R1", 0.0, 0, 15)) == (10.0, ["first"])
    plan = TwoOptionPlan(specs["E1"], [10.0, 10.0 - 2 * EPSILON])
    assert plan.best_insertion(req("R1", 0.0, 0, 15))[1] == ["second"]
