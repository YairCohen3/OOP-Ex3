import copy
import json

import pytest

from algorithm.dispatcher import InsertionDispatcher, NearestDispatcher
from contract.validator import CONTRACT_DIR, validate_output_row
from generator.request_generator import PATTERNS, RequestGenerator
from simulator.simulator import Simulator


@pytest.fixture
def config():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def exact(config):
    """std = 0: every boarding takes exactly the mean, so the simulation is fully predictable."""
    for e in config["building"]["elevators"]:
        e["boarding_time_s"]["std"] = 0
    return config


def req(rid, t, src, dst):
    return {"request_id": rid, "time_s": t, "src": src, "dst": dst}


def events(log, rid):
    return {r["event"]: r for r in log.rows if r["request_id"] == rid}


# --- worked example, docs/allocation-method.md, worked example ---------------------------------------

def test_single_passenger(exact):
    log = Simulator(exact, [req("R1", 0.0, 0, 15)], InsertionDispatcher()).run()
    ev = events(log, "R1")
    assert ev["ASSIGN"]["time_s"] == 0.0 and ev["ASSIGN"]["elevator_id"] == "E1"
    assert ev["PICKUP"]["time_s"] == pytest.approx(2.00)
    assert ev["DROPOFF"]["time_s"] == pytest.approx(29.12, abs=0.01)


def test_two_colleagues_share_e1(exact):
    log = Simulator(exact, [req("R1", 0.0, 0, 15), req("R2", 0.5, 0, 15)], InsertionDispatcher()).run()
    for rid in ("R1", "R2"):
        ev = events(log, rid)
        assert ev["ASSIGN"]["elevator_id"] == "E1"
        assert ev["PICKUP"]["time_s"] == pytest.approx(2.00)
        assert ev["DROPOFF"]["time_s"] == pytest.approx(30.32, abs=0.01)


def test_doors_reopen_for_late_passenger(exact):
    # E1's doors start closing at 3.2; R2 arrives at 4.0, so they reopen and are open again at 6.0
    log = Simulator(exact, [req("R1", 0.0, 0, 15), req("R2", 4.0, 0, 15)], InsertionDispatcher()).run()
    assert events(log, "R2")["ASSIGN"]["elevator_id"] == "E1"
    assert events(log, "R2")["PICKUP"]["time_s"] == pytest.approx(6.0)


# --- the algorithm's forecast equals the simulation when std = 0 ------------------------------

class CheckingDispatcher(InsertionDispatcher):
    """Before applying each ElevatorState, compare the reported time with the plan's forecast."""

    def start(self, config):
        super().start(config)
        self.errors = []

    def on_state(self, state):
        plan = self.plans[state["elevator_id"]]
        stop = plan.stops[0]
        opened = plan.timeline(plan.stops, state["time_s"])[0]
        predicted = opened + stop.n_moving() * plan.spec.board_mean + stop.extra_s + plan.spec.door_close
        self.errors.append(abs(predicted - state["time_s"]))
        super().on_state(state)


@pytest.mark.parametrize("pattern", sorted(PATTERNS))
def test_forecast_matches_simulation(exact, pattern):
    d = CheckingDispatcher()
    Simulator(exact, RequestGenerator(exact).generate(1800, 12, pattern), d).run()
    assert d.errors and max(d.errors) < 1e-6


# --- output.csv ---------------------------------------------------------------------------------

@pytest.mark.parametrize("dispatcher", [InsertionDispatcher, NearestDispatcher])
def test_output_follows_the_contract(config, dispatcher):
    reqs = RequestGenerator(config).generate(1800, 12, "lunch")
    log = Simulator(config, reqs, dispatcher()).run()
    assert len(log.rows) == 3 * len(reqs)
    times = [r["time_s"] for r in log.rows]
    assert times == sorted(times)                       # chronological
    for r in log.rows:
        validate_output_row(r)
    for q in reqs:
        ev = events(log, q["request_id"])
        assert ev["ASSIGN"]["time_s"] == q["time_s"]
        assert ev["ASSIGN"]["time_s"] <= ev["PICKUP"]["time_s"] < ev["DROPOFF"]["time_s"]
        assert ev["PICKUP"]["floor"] == q["src"] and ev["DROPOFF"]["floor"] == q["dst"]
        assert ev["ASSIGN"]["elevator_id"] == ev["PICKUP"]["elevator_id"] == ev["DROPOFF"]["elevator_id"]


def test_same_seed_same_run(config):
    reqs = RequestGenerator(config).generate(1200, 12, "up_peak")
    a = Simulator(copy.deepcopy(config), reqs, InsertionDispatcher()).run().rows
    b = Simulator(copy.deepcopy(config), reqs, InsertionDispatcher()).run().rows
    assert a == b


def test_different_seed_different_boarding_times(config):
    reqs = RequestGenerator(config).generate(1200, 12, "up_peak")
    a = Simulator(copy.deepcopy(config), reqs, InsertionDispatcher()).run().rows
    config["seed"] = 7
    b = Simulator(config, reqs, InsertionDispatcher()).run().rows
    assert a != b


class CapacityWatcher(InsertionDispatcher):
    def start(self, config):
        super().start(config)
        self.max_persons = 0

    def on_state(self, state):
        self.max_persons = max(self.max_persons, state["persons"])
        super().on_state(state)


def test_capacity_is_never_exceeded(config):
    for e in config["building"]["elevators"]:
        e["max_persons"] = 3
    d = CapacityWatcher()
    Simulator(config, RequestGenerator(config).generate(900, 6, "up_peak"), d).run()
    assert d.max_persons == 3  # the cars do fill up, but never beyond the limit


def test_passenger_left_behind_retries_with_suffix(exact):
    # Make E1's routing believe it has room for 10 while the real car takes only 1
    sim = Simulator(exact, [req("R1", 0.0, 0, 5), req("R2", 0.0, 0, 5)], InsertionDispatcher())
    e1 = sim.elevators["E1"]
    e1.plan.spec = copy.copy(e1.spec)
    e1.plan.spec.capacity = 10
    e1.spec.capacity = 1
    log = sim.run()
    attempts = [r["request_id"] for r in log.rows if r["event"] == "ASSIGN" and r["request_id"].startswith("R2")]
    assert attempts == ["R2", "R2.2"]                       # one new call, no storm of retries
    assert set(events(log, "R2")) == {"ASSIGN"}             # could not board the full car
    assert set(events(log, "R2.2")) == {"ASSIGN", "PICKUP", "DROPOFF"}
    # the new call is made when the full car leaves (doors closed at 2.0 + 1.2 + 2.5 = 5.7)
    assert events(log, "R2.2")["ASSIGN"]["time_s"] == pytest.approx(5.7)


def test_duplicate_request_ids_are_rejected(config):
    from contract.validator import ContractError
    reqs = [req("R1", 0, 0, 15), req("R1", 1, 0, 5)]
    with pytest.raises(ContractError, match="duplicate request_id R1"):
        Simulator(config, reqs, InsertionDispatcher())


def test_same_passenger_same_boarding_times_for_every_algorithm(config):
    """Each passenger's random draw comes from its own stream, not from the order of events, so a
    passenger who rides the same elevator under both algorithms gets exactly the same times."""
    reqs = RequestGenerator(config).generate(1800, 8, "up_peak")
    drawn = {}
    for cls in (InsertionDispatcher, NearestDispatcher):
        sim = Simulator(copy.deepcopy(config), reqs, cls())
        original, log = sim.draw_boarding, {}

        def spy(spec, p, action, original=original, log=log):
            log[(p.request_id, action)] = (spec.id, original(spec, p, action))
            return log[(p.request_id, action)][1]
        sim.draw_boarding = spy
        sim.run()
        drawn[cls] = log
    a, b = drawn[InsertionDispatcher], drawn[NearestDispatcher]
    same_car = [k for k in a if k in b and a[k][0] == b[k][0]]
    assert len(same_car) > len(reqs)                       # most passengers ride the same car
    assert all(a[k][1] == b[k][1] for k in same_car)
