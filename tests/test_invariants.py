"""Whole runs checked from the outside (analysis/validate.py): rules, physics and the stops file,
on many request files. Also checks that the checker itself catches broken output."""
import copy
import json

import pytest

from algorithm.dispatcher import FairInsertionDispatcher, InsertionDispatcher
from analysis.validate import buildings, check, edge_cases
from contract.validator import CONTRACT_DIR
from generator.request_generator import RequestGenerator
from simulator.simulator import Simulator


@pytest.fixture(scope="module")
def base():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


def run(config, requests, fair=False):
    dispatcher = FairInsertionDispatcher(0.01) if fair else InsertionDispatcher()
    return Simulator(config, requests, dispatcher).run().rows


@pytest.mark.parametrize("building", ["example", "small_cars", "three_elevators", "slow_boarding"])
@pytest.mark.parametrize("pattern", ["up_peak", "down_peak", "lunch", "interfloor"])
@pytest.mark.parametrize("fair", [False, True])
def test_every_rule_holds(base, building, pattern, fair):
    config = copy.deepcopy(buildings(base)[building])
    for seed in (1, 2):
        config["seed"] = seed
        requests = RequestGenerator(config, seed).generate(900, 10, pattern)
        errors, _, stats = check(config, requests, run(config, requests, fair))
        assert errors == []
        assert stats["passengers"] == len(requests)


@pytest.mark.parametrize("case", sorted(edge_cases()))
def test_edge_cases(base, case):
    requests = edge_cases()[case]
    for fair in (False, True):
        errors, _, stats = check(base, requests, run(base, requests, fair))
        assert errors == [] and stats["passengers"] == len(requests)


def test_times_are_reasonable_at_normal_load(base):
    # 8 calls per minute is within what two elevators can handle
    config = copy.deepcopy(base)
    for pattern in ("up_peak", "down_peak", "lunch", "interfloor"):
        requests = RequestGenerator(config, 3).generate(1800, 8, pattern)
        _, _, s = check(config, requests, run(config, requests))
        assert s["mean_total"] < 180 and s["max_total"] < 900
        assert s["drift"] < 2.5            # late passengers are not much slower than early ones


def test_same_files_give_the_same_output(base):
    requests = RequestGenerator(base, 5).generate(900, 12, "lunch")
    assert run(base, requests) == run(base, requests)


# --- the checker must catch broken output ---------------------------------------------------------

@pytest.fixture(scope="module")
def good(base):
    requests = RequestGenerator(base, 3).generate(600, 8, "lunch")
    return requests, run(base, requests)


def first(rows, event, k=0):
    return [r for r in rows if r["event"] == event][k]


def pickup_of(rows, rid):
    return [r for r in rows if r["request_id"] == rid and r["event"] == "PICKUP"][0]


BREAKS = {
    "wrong drop-off floor": lambda rows: first(rows, "DROPOFF", 5).update(floor=first(rows, "DROPOFF", 5)["floor"] + 1),
    "missing drop-off": lambda rows: rows.remove(first(rows, "DROPOFF", 3)),
    "ride faster than physics": lambda rows: first(rows, "DROPOFF", 7).update(
        time_s=pickup_of(rows, first(rows, "DROPOFF", 7)["request_id"])["time_s"] + 1.0),
    "elevator jumps": lambda rows: first(rows, "PICKUP", 10).update(time_s=first(rows, "PICKUP", 10)["time_s"] - 25),
    "elevator changes": lambda rows: first(rows, "DROPOFF", 2).update(
        elevator_id="E2" if first(rows, "DROPOFF", 2)["elevator_id"] == "E1" else "E1"),
    "late assignment": lambda rows: rows[0].update(time_s=rows[0]["time_s"] + 5),
}


@pytest.mark.parametrize("name", sorted(BREAKS))
def test_checker_catches_broken_output(base, good, name):
    requests, rows = good
    assert check(base, requests, rows)[0] == []
    broken = copy.deepcopy(rows)
    BREAKS[name](broken)
    assert check(base, requests, broken)[0] != []


def test_checker_catches_overfull_car(base, good):
    requests, rows = good
    tiny = copy.deepcopy(base)
    for e in tiny["building"]["elevators"]:
        e["max_persons"] = 1
    assert any("capacity" in e for e in check(tiny, requests, rows)[0])
