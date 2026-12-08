import json

import pytest

from algorithm.dispatcher import InsertionDispatcher
from algorithm.elevator_spec import ElevatorSpec
from contract.validator import CONTRACT_DIR
from generator.request_generator import RequestGenerator
from gui.replay import Replay
from simulator.simulator import Simulator


@pytest.fixture
def config():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture
def e1(config):
    return ElevatorSpec.from_config(config["building"]["elevators"][0])


# --- ElevatorSpec.position ---------------------------------------------------------------------

@pytest.mark.parametrize("a, b", [(0, 1), (0, 10), (12, 3)])
def test_position_starts_and_ends_at_the_floors(e1, a, b):
    assert e1.position(a, b, 0) == pytest.approx(a)
    assert e1.position(a, b, e1.travel_time(a, b)) == pytest.approx(b)


def test_position_is_monotonic(e1):
    total = e1.travel_time(0, 10)
    points = [e1.position(0, 10, total * k / 50) for k in range(51)]
    assert points == sorted(points)


def test_position_half_way_at_half_time(e1):
    # The profile is symmetric, so at half the time the car is half way
    for d in (1, 10):
        assert e1.position(0, d, e1.travel_time(0, d) / 2) == pytest.approx(d / 2)


# --- Replay ------------------------------------------------------------------------------------

@pytest.fixture
def run(config):
    reqs = RequestGenerator(config).generate(900, 10, "lunch")
    rows = Simulator(config, reqs, InsertionDispatcher()).run().rows
    return Replay(config, rows), rows


def test_initial_positions(run, config):
    replay, _ = run
    for e in config["building"]["elevators"]:
        pos, doors, inside = replay.elevator_at(e["id"], 0.0)
        assert pos == e["initial_floor"] and not doors and inside == 0


def test_doors_open_at_every_pickup_and_dropoff(run):
    replay, rows = run
    for r in rows:
        if r["event"] in ("PICKUP", "DROPOFF"):
            pos, doors, _ = replay.elevator_at(r["elevator_id"], r["time_s"] + 1e-6)
            assert pos == pytest.approx(r["floor"]) and doors


def test_counts(run):
    replay, rows = run
    assert replay.delivered_at(replay.duration) == len(replay.passengers)
    assert sum(replay.waiting_at(replay.duration).values()) == 0
    first = rows[0]                                    # right after the first call: one waiting
    assert replay.waiting_at(first["time_s"]) == {first["src"]: 1}


def test_active_requests_and_queues(config):
    # R1 0 -> 15 and R2 0 -> 15 share E1 (worked example)
    for e in config["building"]["elevators"]:
        e["boarding_time_s"]["std"] = 0
    reqs = [{"request_id": "R1", "time_s": 0.0, "src": 0, "dst": 15},
            {"request_id": "R2", "time_s": 0.5, "src": 0, "dst": 15}]
    replay = Replay(config, Simulator(config, reqs, InsertionDispatcher()).run().rows)

    at_1 = replay.active_requests(1.0)
    assert [(q["id"], q["status"], q["elevator_id"]) for q in at_1] == [("R1", "waiting", "E1"),
                                                                          ("R2", "waiting", "E1")]
    assert replay.queue_at("E1", 1.0) == [0, 15]
    assert replay.queue_at("E2", 1.0) == []

    at_10 = replay.active_requests(10.0)
    assert {q["status"] for q in at_10} == {"riding"}
    assert replay.queue_at("E1", 10.0) == [15]

    assert replay.active_requests(31.0) == []
    assert replay.queue_at("E1", 31.0) == []


def test_replay_of_incomplete_output(config):
    """Another group's file may contain a passenger who was assigned but never picked up."""
    rows = [{"request_id": "R1", "time_s": 0.0, "src": 0, "dst": 7, "elevator_id": "E1",
             "event": "ASSIGN", "floor": 0}]
    replay = Replay(config, rows)
    assert replay.elevator_at("E1", 0.5)[2] == 0
    assert replay.waiting_at(0.5) == {0: 1}
