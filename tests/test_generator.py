import json

import pytest

from contract.csv_io import read_requests, write_requests
from contract.validator import CONTRACT_DIR, validate_request
from generator.request_generator import PATTERNS, RequestGenerator


@pytest.fixture
def config():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


def test_same_seed_same_requests(config):
    a = RequestGenerator(config).generate(600, 10, "up_peak")
    b = RequestGenerator(config).generate(600, 10, "up_peak")
    assert a == b


def test_different_seed_different_requests(config):
    a = RequestGenerator(config, seed=1).generate(600, 10, "up_peak")
    b = RequestGenerator(config, seed=2).generate(600, 10, "up_peak")
    assert a != b


@pytest.mark.parametrize("pattern", sorted(PATTERNS))
def test_every_request_is_valid(config, pattern):
    for r in RequestGenerator(config).generate(1800, 20, pattern):
        validate_request(config, r)


def test_sorted_per_contract(config):
    reqs = RequestGenerator(config).generate(1800, 30, "lunch")
    keys = [(r["time_s"], r["request_id"]) for r in reqs]
    assert keys == sorted(keys)


def test_ids_unique_and_without_dot(config):
    ids = [r["request_id"] for r in RequestGenerator(config).generate(1800, 30, "lunch")]
    assert len(ids) == len(set(ids))
    assert not any("." in i for i in ids)  # '.' is reserved for retries (R42.2)


def test_arrival_rate(config):
    # 10/min for 2 hours -> about 1200 requests
    n = len(RequestGenerator(config).generate(7200, 10, "interfloor"))
    assert 1080 < n < 1320


@pytest.mark.parametrize("pattern", sorted(PATTERNS))
def test_pattern_mix(config, pattern):
    reqs = RequestGenerator(config).generate(36000, 20, pattern)
    p_in, p_out, _ = PATTERNS[pattern]
    incoming = sum(r["src"] == 0 for r in reqs) / len(reqs)
    outgoing = sum(r["dst"] == 0 for r in reqs) / len(reqs)
    assert incoming == pytest.approx(p_in, abs=0.03)
    assert outgoing == pytest.approx(p_out, abs=0.03)


def test_lobby_default_without_metadata(config):
    del config["building"]["metadata"]
    assert RequestGenerator(config).lobby == 0


def test_lobby_fallback_to_lowest_floor(config):
    del config["building"]["metadata"]
    config["building"]["floors"] = {"min": 1, "max": 20}
    for e in config["building"]["elevators"]:
        e["floors"] = {"min": 1, "max": 20}
        e["initial_floor"] = 1
    assert RequestGenerator(config).lobby == 1


def test_unknown_pattern(config):
    with pytest.raises(ValueError):
        RequestGenerator(config).generate(60, 10, "rush")


def test_csv_roundtrip(config, tmp_path):
    reqs = RequestGenerator(config).generate(600, 10, "up_peak")
    path = tmp_path / "requests.csv"
    write_requests(reqs, path)
    assert path.read_text(encoding="utf-8").splitlines()[0] == "request_id,time_s,src,dst"
    assert read_requests(path) == reqs
