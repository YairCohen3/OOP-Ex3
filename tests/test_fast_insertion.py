"""The fast insertion search must give the same answer as the plain reference search."""
import json

import pytest

from algorithm.dispatcher import FairInsertionDispatcher, InsertionDispatcher
from contract.validator import CONTRACT_DIR
from generator.request_generator import RequestGenerator
from simulator.simulator import Simulator
from tests.reference_insertion import reference_best_insertion


def same(stops_a, stops_b):
    key = lambda stops: [(s.floor, s.pickups, s.dropoffs, round(s.extra_s, 9)) for s in stops]
    return key(stops_a) == key(stops_b)


class ComparingDispatcher(FairInsertionDispatcher):
    """Before every decision, asks every elevator both ways and records any difference.
    fairness 0 = plain Insertion."""

    def start(self, config):
        FairInsertionDispatcher.start(self, config)
        self.checked, self.differences = 0, []

    def on_request(self, request):
        for plan in self.plans.values():
            fast, ref = plan.best_insertion(request), reference_best_insertion(plan, request)
            self.checked += 1
            if (fast is None) != (ref is None):
                self.differences.append((request["request_id"], "feasibility"))
            elif fast is not None and (abs(fast[0] - ref[0]) > 1e-6 or not same(fast[1], ref[1])):
                self.differences.append((request["request_id"], fast[0], ref[0]))
        return FairInsertionDispatcher.on_request(self, request)


@pytest.fixture
def config():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


@pytest.mark.parametrize("pattern,rate,capacity", [
    ("up_peak", 12, None), ("down_peak", 12, None), ("lunch", 12, None), ("interfloor", 10, None),
    ("up_peak", 8, 3), ("lunch", 8, 2),                 # small cars: the capacity rule matters
])
def test_fast_search_equals_reference(config, pattern, rate, capacity):
    if capacity:
        for e in config["building"]["elevators"]:
            e["max_persons"] = capacity
    d = ComparingDispatcher(0.0)
    Simulator(config, RequestGenerator(config).generate(900, rate, pattern), d).run()
    assert d.checked > 100
    assert d.differences == []


@pytest.mark.parametrize("pattern,rate,fairness", [
    ("up_peak", 12, 0.03), ("lunch", 12, 0.03), ("interfloor", 10, 0.3), ("down_peak", 12, 1.0),
])
def test_fast_search_with_fairness_equals_reference(config, pattern, rate, fairness):
    d = ComparingDispatcher(fairness)
    Simulator(config, RequestGenerator(config).generate(900, rate, pattern), d).run()
    assert d.checked > 100
    assert d.differences == []
