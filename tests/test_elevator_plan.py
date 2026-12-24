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
    """Test double: two options with preset added times."""

    def __init__(self, spec, deltas):
        super().__init__(spec, anchor_floor=0)
        self.deltas = deltas

    def _options(self, sched, src, dst, now):
        yield self.deltas[0], "first"
        yield self.deltas[1], "second"

    def _build(self, recipe, rid, src, dst, due):
        return [recipe]


def test_route_choice_ignores_differences_below_epsilon(specs):
    """Options whose added times differ by less than EPSILON are a tie and the first one found is
    kept, so single-precision rounding on the ESP32 cannot change the route."""
    from algorithm.elevator_plan import EPSILON
    plan = TwoOptionPlan(specs["E1"], [10.0, 10.0 - EPSILON / 2])
    assert plan.best_insertion(req("R1", 0.0, 0, 15)) == (10.0, ["first"])
    plan = TwoOptionPlan(specs["E1"], [10.0, 10.0 - 2 * EPSILON])
    assert plan.best_insertion(req("R1", 0.0, 0, 15))[1] == ["second"]


# --- fairness penalty --------------------------------------------------------------------------------

def test_due_time_is_twice_the_direct_trip_plus_30_s(specs):
    plan = idle_plan(specs["E1"])
    direct = specs["E1"].travel_time(0, 15)
    assert plan.due_time(req("R1", 10.0, 0, 15)) == pytest.approx(10.0 + 2 * direct + 30)


def test_penalty_counts_only_seconds_late_squared(specs):
    plan = idle_plan(specs["E1"])
    stops = [Stop(15, dropoffs=["A", "B"], due={"A": 0.0, "B": 1000.0})]
    t = plan.timeline(stops, 0.0)[0]
    assert plan.penalty(stops, 0.0) == pytest.approx(t * t)      # A is t late, B is on time


def test_chosen_drop_off_stop_records_the_due_time(specs):
    plan = idle_plan(specs["E1"])
    _, stops = plan.best_insertion(R1)
    assert stops[-1].due == {"R1": pytest.approx(plan.due_time(R1))}
    assert stops[-1].copy().due == stops[-1].due


def test_penalty_changes_the_route_to_protect_a_late_passenger(specs):
    # On board: X (to 1), Y and Z (to 3), and A (to 8), who is already 40 s late. B calls at 3,
    # going to 6. Cheapest total: drop B at 6 on the way, A waits. With the penalty A goes first.
    def plan(fairness):
        return ElevatorPlan(specs["E1"], anchor_floor=0, anchor_time=100.0, onboard=4, fairness=fairness,
                            stops=[Stop(1, dropoffs=["X"]), Stop(3, dropoffs=["Y", "Z"]),
                                   Stop(8, dropoffs=["A"], due={"A": 60.0})])
    b = req("B", 100.0, 3, 6)
    floors = lambda option: [s.floor for s in option[1]]
    assert floors(plan(0.0).best_insertion(b)) == [1, 3, 6, 8]
    assert floors(plan(1.0).best_insertion(b)) == [1, 3, 8, 6]


# --- riders get off at the first stop on their floor --------------------------------------------------

def floors_and_drops(stops):
    return [(s.floor, s.pickups, s.dropoffs) for s in stops]


def test_rider_gets_off_at_an_earlier_stop_on_their_floor():
    # A is inside and going to 4. A new stop at 4 (for B) comes first: A gets off there, and the
    # later stop at 4, now empty, is removed. This was a real bug: a rider stayed in and rode on.
    stops = [Stop(8, dropoffs=["X"]), Stop(4, pickups=["B"]), Stop(15, dropoffs=["B"]),
             Stop(4, dropoffs=["A"], due={"A": 99.0})]
    out = ElevatorPlan._get_off_early(stops)
    assert floors_and_drops(out) == [(8, [], ["X"]), (4, ["B"], ["A"]), (15, [], ["B"])]
    assert out[1].due == {"A": 99.0}


def test_rider_picked_up_later_does_not_move_back():
    stops = [Stop(8), Stop(4, pickups=["B"]), Stop(6, pickups=["C"]), Stop(4, dropoffs=["B", "C"])]
    out = ElevatorPlan._get_off_early(stops)
    assert floors_and_drops(out)[-1] == (4, [], ["B", "C"])


def test_stop_zero_is_never_changed():
    # the elevator may already be at stop 0 with its doors open
    stops = [Stop(4, pickups=["B"]), Stop(9, dropoffs=["B"]), Stop(4, dropoffs=["A"])]
    assert floors_and_drops(ElevatorPlan._get_off_early(stops))[0] == (4, ["B"], [])
