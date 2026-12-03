import pytest

from contract.csv_io import read_output
from simulator.event_log import EventLog
from simulator.passenger import Passenger


def r1():
    p = Passenger("R1", 3.10, 0, 7)
    p.elevator_id = "E1"
    return p


def test_passenger_times():
    p = r1()
    assert not p.arrived
    p.pickup_time, p.dropoff_time = 5.10, 22.22
    assert p.arrived
    assert p.total_time() == pytest.approx(19.12)


def test_passenger_as_request():
    assert r1().as_request() == {"request_id": "R1", "time_s": 3.10, "src": 0, "dst": 7}


def test_contract_example_roundtrip(tmp_path):
    """The exact example from contract §12."""
    log, p = EventLog(), r1()
    log.record(p, "ASSIGN", 3.10, 0)
    log.record(p, "PICKUP", 5.10, 0)
    log.record(p, "DROPOFF", 22.22, 7)
    path = tmp_path / "output.csv"
    log.write_csv(path)

    assert path.read_text(encoding="utf-8").splitlines() == [
        "request_id,time_s,src,dst,elevator_id,event,floor",
        "R1,3.10,0,7,E1,ASSIGN,0",
        "R1,5.10,0,7,E1,PICKUP,0",
        "R1,22.22,0,7,E1,DROPOFF,7",
    ]
    assert read_output(path) == log.rows


def test_unknown_event_rejected():
    with pytest.raises(ValueError):
        EventLog().record(r1(), "ARRIVE", 1.0, 0)
