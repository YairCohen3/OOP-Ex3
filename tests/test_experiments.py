import pytest

from analysis.experiments import compare, paired
from analysis.experiments import run_one


def test_compare_paired_gain():
    c = compare([(90, 100), (80, 100), (110, 100)])     # insertion, nearest
    assert c["insertion"] == pytest.approx(93.333, abs=1e-3)
    assert c["gain_pct"] == pytest.approx((10 + 20 - 10) / 3)
    assert c["wins"] == 2 and c["n"] == 3


def test_paired_groups_by_condition():
    rows = [{"algorithm": a, "pattern": "lunch", "rate": 8.0, "seed": s, "mean_total": v}
            for a, s, v in [("insertion", 1, 10), ("nearest", 1, 12), ("insertion", 2, 9), ("nearest", 2, 9)]]
    assert paired(rows, "mean_total") == {("lunch", 8.0): [(10, 12), (9, 9)]}


def test_run_one_is_deterministic():
    import json
    from contract.validator import CONTRACT_DIR
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        config = json.load(f)
    a = run_one((config, "insertion", "lunch", 4, 3))
    b = run_one((config, "insertion", "lunch", 4, 3))
    a.pop("runtime_s"), b.pop("runtime_s")
    assert a == b and a["unfinished"] == 0
