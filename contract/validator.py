"""Validation of the shared class contract.

Two layers:
1. JSON Schema (contract/elevator-contract.schema.json) - structure and types.
2. Semantic rules from section 13 of the contract, which the schema cannot express.
"""
import json
from pathlib import Path

import jsonschema

from algorithm.elevator_spec import expand_floors

CONTRACT_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = CONTRACT_DIR / "elevator-contract.schema.json"


class ContractError(ValueError):
    """Raised when data violates the contract."""


def load_schema():
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        return json.load(f)


def floors_to_set(floors):
    """Expand a `Floors` value (range object or explicit array) into a set of ints."""
    if isinstance(floors, dict) and floors["max"] < floors["min"]:
        raise ContractError(f"floors range has max < min: {floors}")
    return expand_floors(floors)


_validators = {}  # definition name -> compiled validator, built once (validating thousands of requests)


def _validator(definition):
    if definition not in _validators:
        schema = load_schema()
        if definition is not None:
            schema = {**schema, "$ref": f"#/$defs/{definition}"}
        _validators[definition] = jsonschema.Draft202012Validator(schema)
    return _validators[definition]


def _schema_validate(instance, definition=None):
    try:
        _validator(definition).validate(instance)
    except jsonschema.ValidationError as e:
        raise ContractError(f"schema violation at {list(e.absolute_path)}: {e.message}") from e


def validate_config(config):
    """Validate a SimulationConfig against the schema and rules 1-5, 7."""
    _schema_validate(config)
    building = config["building"]
    building_floors = floors_to_set(building["floors"])  # rule 4

    ids = [e["id"] for e in building["elevators"]]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:  # rule 1
        raise ContractError(f"duplicate elevator ids: {sorted(duplicates)}")

    for e in building["elevators"]:
        floors = floors_to_set(e["floors"])  # rule 4
        if not floors <= building_floors:  # rule 2
            raise ContractError(
                f"elevator {e['id']} serves floors outside the building: {sorted(floors - building_floors)}")
        if e["initial_floor"] not in floors:  # rule 3
            raise ContractError(f"elevator {e['id']} initial_floor {e['initial_floor']} is not one of its floors")
        bt = e["boarding_time_s"]
        if bt["min"] > bt["mean"]:  # rule 5
            raise ContractError(f"elevator {e['id']} boarding_time_s has min > mean")

    lobby = building.get("metadata", {}).get("lobby_floor")
    if lobby is not None and lobby not in building_floors:  # rule 7
        raise ContractError(f"lobby_floor {lobby} is not a building floor")


def elevators_serving(config, src, dst):
    """Ids of elevators that stop at both src and dst."""
    return [e["id"] for e in config["building"]["elevators"]
            if {src, dst} <= floors_to_set(e["floors"])]


def validate_request(config, request):
    """Validate a Request against the schema and rule 6."""
    _schema_validate(request, "Request")
    if request["src"] == request["dst"]:
        raise ContractError(f"request {request['request_id']} has src == dst")
    if not elevators_serving(config, request["src"], request["dst"]):
        raise ContractError(f"request {request['request_id']}: no elevator serves both src and dst")


def validate_response(config, request, response):
    """Validate a Response against the schema and rule 8."""
    _schema_validate(response, "Response")
    if response["request_id"] != request["request_id"]:
        raise ContractError("response request_id does not match the request")
    if response["elevator_id"] not in elevators_serving(config, request["src"], request["dst"]):
        raise ContractError(
            f"elevator {response['elevator_id']} does not serve both {request['src']} and {request['dst']}")


def validate_requests(config, requests):
    """Validate a whole request list: every request (rule 6) and unique ids (contract §9)."""
    seen = set()
    for r in requests:
        validate_request(config, r)
        if r["request_id"] in seen:
            raise ContractError("duplicate request_id %s" % r["request_id"])
        seen.add(r["request_id"])


def validate_state(state):
    """Validate an ElevatorState against the schema."""
    _schema_validate(state, "ElevatorState")


def validate_output_row(row):
    """Validate one output.csv row (OutputCsvRow) against the schema."""
    _schema_validate(row, "OutputCsvRow")
