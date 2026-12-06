import json
import math

import pytest

from algorithm.elevator_spec import ElevatorSpec, expand_floors
from contract.validator import CONTRACT_DIR


@pytest.fixture
def specs():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        config = json.load(f)
    return {e["id"]: ElevatorSpec.from_config(e) for e in config["building"]["elevators"]}


def test_from_config_maps_contract_keys(specs):
    e1 = specs["E1"]
    assert e1.id == "E1"
    assert e1.capacity == 13
    assert e1.speed == 0.8 and e1.accel == 0.3
    assert e1.door_open == 2.0 and e1.door_close == 2.5
    assert e1.board_mean == 1.2
    assert e1.floors == set(range(-2, 21))


def test_expand_floors():
    assert expand_floors({"min": -1, "max": 1}) == {-1, 0, 1}
    assert expand_floors([0, 10]) == {0, 10}


def test_serves(specs):
    assert specs["E2"].serves(0, 15)
    assert not specs["E2"].serves(0, 5)  # E2 skips floors 1-9


def test_travel_zero_distance(specs):
    assert specs["E1"].travel_time(7, 7) == 0.0


def test_travel_short_trip(specs):
    # E1: threshold v²/a = 0.64/0.3 ≈ 2.13 floors; 1 floor is a short trip
    assert specs["E1"].travel_time(0, 1) == pytest.approx(2 * math.sqrt(1 / 0.3))


def test_travel_long_trip(specs):
    assert specs["E1"].travel_time(0, 10) == pytest.approx(10 / 0.8 + 0.8 / 0.3)


def test_travel_is_symmetric(specs):
    assert specs["E1"].travel_time(12, 3) == specs["E1"].travel_time(3, 12)


def test_travel_continuous_at_threshold(specs):
    # Both formulas must agree exactly at Δ = v²/a, otherwise the model has a jump
    e = specs["E1"]
    d = e.speed ** 2 / e.accel
    assert 2 * math.sqrt(d / e.accel) == pytest.approx(d / e.speed + e.speed / e.accel)


def test_stop_penalty_equals_v_over_a(specs):
    # An extra stop on a long trip costs exactly v/a of travel time
    e = specs["E1"]
    with_stop = e.travel_time(0, 5) + e.travel_time(5, 10)
    assert with_stop - e.travel_time(0, 10) == pytest.approx(e.speed / e.accel)


def test_dwell_forecast_uses_mean(specs):
    # 2 out + 1 in, mean 1.2: 2.0 + 3*1.2 + 2.5 = 8.1
    assert specs["E1"].dwell_time(3) == pytest.approx(8.1)


def test_dwell_with_actual_boarding(specs):
    assert specs["E1"].dwell_time(3, boarding_total=4.0) == pytest.approx(8.5)


def test_worked_example_r1(specs):
    """docs/04-allocation-method.md, worked example: R1 (t=0, 0 -> 15) arrives at 29.12 with E1, 33.63 with E2."""
    def arrival(e):
        doors_open_at_0 = e.travel_time(e.initial_floor, 0) + e.door_open
        depart_0 = doors_open_at_0 + e.board_mean + e.door_close
        return depart_0 + e.travel_time(0, 15) + e.door_open

    assert arrival(specs["E1"]) == pytest.approx(29.12, abs=0.01)
    assert arrival(specs["E2"]) == pytest.approx(33.63, abs=0.01)
