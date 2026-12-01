import copy
import json

import pytest

from contract.validator import (CONTRACT_DIR, ContractError, floors_to_set, validate_config,
                                validate_request, validate_response)


@pytest.fixture
def config():
    with open(CONTRACT_DIR / "example.config.json", encoding="utf-8") as f:
        return json.load(f)


def test_example_config_is_valid(config):
    validate_config(config)


def test_floors_range_and_array():
    assert floors_to_set({"min": -1, "max": 2}) == {-1, 0, 1, 2}
    assert floors_to_set([0, 10, 11]) == {0, 10, 11}


def test_extra_key_rejected(config):
    config["building"]["color"] = "red"
    with pytest.raises(ContractError):
        validate_config(config)


def test_duplicate_elevator_ids(config):
    config["building"]["elevators"][1]["id"] = "E1"
    with pytest.raises(ContractError, match="duplicate"):
        validate_config(config)


def test_elevator_floors_outside_building(config):
    config["building"]["elevators"][1]["floors"] = [0, 21]
    with pytest.raises(ContractError, match="outside"):
        validate_config(config)


def test_initial_floor_not_served(config):
    config["building"]["elevators"][1]["initial_floor"] = 5
    with pytest.raises(ContractError, match="initial_floor"):
        validate_config(config)


def test_inverted_range(config):
    config["building"]["floors"] = {"min": 5, "max": 1}
    with pytest.raises(ContractError, match="max < min"):
        validate_config(config)


def test_boarding_min_above_mean(config):
    config["building"]["elevators"][0]["boarding_time_s"]["min"] = 5
    with pytest.raises(ContractError, match="min > mean"):
        validate_config(config)


def test_lobby_outside_building(config):
    config["building"]["metadata"]["lobby_floor"] = 99
    with pytest.raises(ContractError, match="lobby_floor"):
        validate_config(config)


def test_request_rules(config):
    validate_request(config, {"request_id": "R1", "time_s": 0, "src": 0, "dst": 15})
    with pytest.raises(ContractError, match="src == dst"):
        validate_request(config, {"request_id": "R2", "time_s": 0, "src": 3, "dst": 3})
    bad = copy.deepcopy(config)
    bad["building"]["elevators"] = [bad["building"]["elevators"][1]]  # only E2: no floor 5
    with pytest.raises(ContractError, match="no elevator"):
        validate_request(bad, {"request_id": "R3", "time_s": 0, "src": 0, "dst": 5})


def test_response_rules(config):
    req = {"request_id": "R1", "time_s": 0, "src": 0, "dst": 5}
    validate_response(config, req, {"request_id": "R1", "elevator_id": "E1"})
    with pytest.raises(ContractError, match="does not serve"):
        validate_response(config, req, {"request_id": "R1", "elevator_id": "E2"})
