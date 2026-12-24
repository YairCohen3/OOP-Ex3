import json

import pytest

from algorithm.dispatcher import InsertionDispatcher
from analysis.metrics import stops_from_rows, write_stops
from contract.validator import CONTRACT_DIR
from generator.request_generator import RequestGenerator
from simulator.simulator import Simulator


@pytest.fixture
def exact():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        config = json.load(f)
    for e in config["building"]["elevators"]:
        e["boarding_time_s"]["std"] = 0
    return config


def req(rid, t, src, dst):
    return {"request_id": rid, "time_s": t, "src": src, "dst": dst}


def test_shared_trip_gives_two_stops(exact):
    rows = Simulator(exact, [req("R1", 0, 0, 15), req("R2", 0.5, 0, 15)], InsertionDispatcher()).run().rows
    stops = stops_from_rows(rows)
    assert [(s["elevator_id"], s["floor"], s["picked_up"], s["dropped_off"]) for s in stops] == [
        ("E1", 0, ["R1", "R2"], []), ("E1", 15, [], ["R1", "R2"])]
    assert stops[0]["time_s"] == pytest.approx(2.0)


def test_late_boarder_gets_a_line_at_their_own_time(exact):
    # R2 arrives while the doors close: they reopen. One line per (elevator, floor, time), so R2 is
    # not listed under the stop that opened before they called.
    rows = Simulator(exact, [req("R1", 0, 0, 15), req("R2", 4.0, 0, 15)], InsertionDispatcher()).run().rows
    stops = stops_from_rows(rows)
    assert [(s["floor"], s["picked_up"], s["dropped_off"]) for s in stops] == [
        (0, ["R1"], []), (0, ["R2"], []), (15, [], ["R1", "R2"])]
    assert stops[1]["time_s"] >= 4.0


def test_every_event_is_in_exactly_one_stop(exact, tmp_path):
    reqs = RequestGenerator(exact).generate(900, 10, "lunch")
    stops = stops_from_rows(Simulator(exact, reqs, InsertionDispatcher()).run().rows)
    assert sorted(r for s in stops for r in s["picked_up"]) == sorted(q["request_id"] for q in reqs)
    assert sorted(r for s in stops for r in s["dropped_off"]) == sorted(q["request_id"] for q in reqs)
    times = [s["time_s"] for s in stops]
    assert times == sorted(times)
    called = {q["request_id"]: q["time_s"] for q in reqs}
    assert all(s["time_s"] >= called[r] for s in stops for r in s["picked_up"])   # never before the call
    path = tmp_path / "stops.csv"
    write_stops(stops, path)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "time_s,elevator_id,floor,picked_up,dropped_off" and len(lines) == len(stops) + 1
