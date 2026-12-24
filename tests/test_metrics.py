import pytest

from analysis.metrics import Metrics, percentile


def row(rid, t, event, src=0, dst=7, eid="E1"):
    return {"request_id": rid, "time_s": t, "src": src, "dst": dst, "elevator_id": eid,
            "event": event, "floor": src if event != "DROPOFF" else dst}


def trip(rid, assign, pickup, dropoff):
    return [row(rid, assign, "ASSIGN"), row(rid, pickup, "PICKUP"), row(rid, dropoff, "DROPOFF")]


def test_contract_example():
    s = Metrics(trip("R1", 3.10, 5.10, 22.22)).summary()
    assert s["passengers"] == 1
    assert s["mean_wait"] == pytest.approx(2.00)
    assert s["mean_total"] == pytest.approx(19.12)


def test_mean_and_max():
    m = Metrics(trip("R1", 0, 5, 20) + trip("R2", 0, 10, 40))
    s = m.summary()
    assert s["mean_total"] == pytest.approx(30)
    assert s["max_total"] == pytest.approx(40)
    assert s["max_wait"] == pytest.approx(10)


def test_percentile_nearest_rank():
    values = list(range(1, 101))        # 1..100
    assert percentile(values, 95) == 95
    assert percentile([7], 95) == 7
    assert percentile([1, 2, 3, 4], 50) == 2


def test_retry_counts_from_the_first_call():
    # R2 called at 0 but could not board; R2.2 called at 8 and arrived at 50
    rows = trip("R1", 0, 2, 30) + [row("R2", 0, "ASSIGN")] + trip("R2.2", 8, 12, 50)
    m = Metrics(rows)
    assert m.retries == 1
    assert m.summary()["passengers"] == 2
    assert sorted(m.totals()) == [30, 50]   # R2's total is 50 - 0, not 50 - 8


def test_unfinished_passenger_is_reported_not_averaged():
    m = Metrics(trip("R1", 0, 2, 30) + [row("R2", 5, "ASSIGN")])
    s = m.summary()
    assert s["passengers"] == 1 and s["unfinished"] == 1 and s["retries"] == 0


def test_compare_table():
    table = Metrics.compare({"insertion": Metrics(trip("R1", 0, 2, 30)),
                             "nearest": Metrics(trip("R1", 0, 4, 40))})
    lines = table.splitlines()
    assert lines[0].split()[:2] == ["run", "passengers"]
    assert lines[1].startswith("insertion") and "30.0" in lines[1]
    assert lines[2].startswith("nearest") and "40.0" in lines[2]


def test_empty_output_does_not_crash():
    s = Metrics([]).summary()
    assert s["passengers"] == 0 and s["mean_total"] is None
    assert "-" in Metrics.compare({"empty": Metrics([])})


def test_fairness_metrics():
    # R1 rides 0 -> 7 straight; R2 (0 -> 3) rides 0 -> 7 -> 3: the car moved away from floor 3
    rows = (trip("R1", 0, 5, 20) + [row("R2", 0, "ASSIGN", 0, 3), row("R2", 5, "PICKUP", 0, 3),
                                    row("R2", 30, "DROPOFF", 0, 3)])
    f = Metrics(rows).fairness()
    assert f["std_total"] == pytest.approx(5.0)          # totals 20 and 30
    assert f["max_ride"] == pytest.approx(25)
    assert f["away_share"] == pytest.approx(0.5)


def test_fairness_metrics_when_nothing_arrived():
    assert Metrics([row("R1", 0, "ASSIGN")]).fairness() == {"std_total": None, "max_ride": None,
                                                           "away_share": None}
