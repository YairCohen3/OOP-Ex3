import json

import pytest

from algorithm.dispatcher import (EPSILON, Dispatcher, InsertionDispatcher, NearestDispatcher,
                                  PlanBasedDispatcher)
from algorithm.stop import Stop
from contract.validator import CONTRACT_DIR, validate_response


@pytest.fixture
def config():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


def req(rid, t, src, dst):
    return {"request_id": rid, "time_s": t, "src": src, "dst": dst}


R1 = req("R1", 0.0, 0, 15)
R2 = req("R2", 0.5, 0, 15)


def test_interface_methods_must_be_implemented():
    d = Dispatcher()
    for call in (lambda: d.start({}), lambda: d.on_request({}), lambda: d.on_state({})):
        with pytest.raises(NotImplementedError):
            call()


# --- worked example, docs/allocation-method.md, worked example ---------------------------------------

def test_insertion_groups_both_passengers_in_e1(config):
    d = InsertionDispatcher()
    d.start(config)
    assert d.on_request(R1)["elevator_id"] == "E1"
    assert d.on_request(R2)["elevator_id"] == "E1"
    assert d.plans["E1"].queue() == [0, 15]
    assert d.plans["E2"].queue() == []


def test_nearest_uses_the_same_routing(config):
    # Elevators order stops by insertion, so Nearest also sees that merging R2 into E1 picks it up first
    d = NearestDispatcher()
    d.start(config)
    assert d.on_request(R1)["elevator_id"] == "E1"
    assert d.on_request(R2)["elevator_id"] == "E1"


def busy_e1(config, cls):
    """E1 leaving floor 10 with riders X (to 11) and A (to 20); E2 idle on floor 20."""
    config["building"]["elevators"][1]["initial_floor"] = 20
    d = cls()
    d.start(config)
    plan = d.plans["E1"]
    plan.anchor_floor, plan.onboard = 10, 2
    plan.stops = [Stop(11, dropoffs=["X"]), Stop(20, dropoffs=["A"])]
    return d


def test_algorithms_differ_when_others_would_be_delayed(config):
    """The A/B case: E1 stops at 11 anyway and picks up first, but the extra stop at 12 delays A;
    E2 is slower to arrive but delays nobody."""
    r = req("R5", 0.0, 11, 12)
    assert busy_e1(config, NearestDispatcher).on_request(r)["elevator_id"] == "E1"
    assert busy_e1(config, InsertionDispatcher).on_request(r)["elevator_id"] == "E2"


def test_only_eligible_elevator_is_chosen(config):
    for cls in (InsertionDispatcher, NearestDispatcher):
        d = cls()
        d.start(config)
        assert d.on_request(req("R1", 0, 0, 5))["elevator_id"] == "E1"  # E2 skips floor 5


def test_responses_follow_the_contract(config):
    d = InsertionDispatcher()
    d.start(config)
    for r in (R1, R2, req("R3", 1.0, 12, 3)):
        validate_response(config, r, d.on_request(r))


def test_on_state_reaches_the_right_plan(config):
    d = InsertionDispatcher()
    d.start(config)
    d.on_request(R1)
    d.on_state({"elevator_id": "E1", "time_s": 6.1, "floor": 0, "queue": [15]})
    assert d.plans["E1"].anchor_time == 6.1
    assert d.plans["E1"].queue() == [15]
    assert d.plans["E2"].anchor_time == 0.0


# --- tie-breaking ------------------------------------------------------------------------------

class FixedCosts(PlanBasedDispatcher):
    """Test double: each elevator reports a preset cost."""

    def __init__(self, costs):
        self.costs = costs

    def evaluate(self, plan, request):
        return self.costs[plan.spec.id], []


def choose(config, costs):
    d = FixedCosts(costs)
    d.start(config)
    return d.on_request(R1)["elevator_id"]


def test_exact_tie_goes_to_first_in_config(config):
    assert choose(config, {"E1": 30.0, "E2": 30.0}) == "E1"


def test_difference_below_epsilon_is_a_tie(config):
    assert choose(config, {"E1": 30.0, "E2": 30.0 - EPSILON / 2}) == "E1"


def test_difference_above_epsilon_wins(config):
    assert choose(config, {"E1": 30.0, "E2": 30.0 - 2 * EPSILON}) == "E2"


def test_config_order_decides_not_the_id(config):
    config["building"]["elevators"].reverse()  # E2 is now listed first
    assert choose(config, {"E1": 30.0, "E2": 30.0}) == "E2"


def test_round_robin_takes_turns(config):
    from algorithm.dispatcher import RoundRobinDispatcher
    d = RoundRobinDispatcher()
    d.start(config)
    cars = [d.on_request(req("R%d" % i, i, 0, 15))["elevator_id"] for i in range(1, 5)]
    assert cars == ["E1", "E2", "E1", "E2"]
    assert d.on_request(req("R5", 5, 0, 5))["elevator_id"] == "E1"   # only E1 stops at 5


def test_closest_car_counts_floors_only(config):
    """The closest car wins even when it is busy: E1 stands at 0 with three riders to 20, E2 is
    idle at 10. A call at floor 0 goes to E1 (0 floors away); a call at 12 goes to E2."""
    from algorithm.dispatcher import ClosestCarDispatcher
    for src, dst, car in [(0, 15, "E1"), (12, 0, "E2")]:
        d = ClosestCarDispatcher()
        d.start(config)
        d.plans["E1"].stops = [Stop(0, pickups=["A", "B", "C"]), Stop(20, dropoffs=["A", "B", "C"])]
        assert d.on_request(req("R1", 0.0, src, dst))["elevator_id"] == car


@pytest.mark.parametrize("name", ["round_robin", "closest"])
def test_classic_baselines_give_valid_runs(config, name):
    from algorithm.dispatcher import ALGORITHMS
    from simulator.simulator import Simulator
    from generator.request_generator import RequestGenerator
    reqs = RequestGenerator(config).generate(600, 10, "lunch")
    rows = Simulator(config, reqs, ALGORITHMS[name]()).run().rows
    assert len(rows) == 3 * len(reqs)


# --- fairness penalty --------------------------------------------------------------------------------

def test_fairness_zero_is_plain_insertion(config):
    from algorithm.dispatcher import FairInsertionDispatcher
    from generator.request_generator import RequestGenerator
    from simulator.simulator import Simulator
    reqs = RequestGenerator(config).generate(900, 10, "lunch")
    plain = Simulator(config, reqs, InsertionDispatcher()).run().rows
    assert Simulator(config, reqs, FairInsertionDispatcher(0.0)).run().rows == plain


def test_elevators_route_with_the_dispatchers_fairness(config):
    from algorithm.dispatcher import FairInsertionDispatcher
    from simulator.simulator import Simulator
    sim = Simulator(config, [req("R1", 0, 0, 5)], FairInsertionDispatcher(0.2))
    assert all(e.plan.fairness == 0.2 for e in sim.elevators.values())
    assert all(e.plan.fairness == 0.0 for e in Simulator(config, [req("R1", 0, 0, 5)],
                                                         InsertionDispatcher()).elevators.values())


def test_fairness_protects_the_slowest_passenger(config):
    # One of the experiment's scenarios (down_peak, 8/min, seed 1): the slowest passenger gains a lot
    from algorithm.dispatcher import FairInsertionDispatcher
    from analysis.metrics import Metrics
    from generator.request_generator import RequestGenerator
    from simulator.simulator import Simulator
    config["seed"] = 1
    reqs = RequestGenerator(config, 1).generate(1800, 8, "down_peak")
    plain = Metrics(Simulator(config, reqs, InsertionDispatcher()).run().rows).summary()
    fair = Metrics(Simulator(config, reqs, FairInsertionDispatcher(0.01)).run().rows).summary()
    assert fair["max_total"] < 0.9 * plain["max_total"]
