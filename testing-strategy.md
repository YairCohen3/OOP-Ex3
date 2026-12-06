# 5. Testing Strategy

Every claim in the design is checked automatically. **120 tests** (`pytest`) run on every push in
GitHub Actions, in about 30 s.

## Layers

| Layer | What it proves | Tests |
|---|---|---|
| Contract | schema + the 8 rules of §13; our CSV files match the contract exactly | `test_contract` (11), `test_event_log` (4) |
| Unit | physics, stops, plan, insertion, tie-breaking | `test_elevator_spec` (12), `test_stop` (5), `test_elevator_plan` (12), `test_dispatcher` (11) |
| Statistical | generated requests: valid, sorted, deterministic per seed, correct rate and pattern mix (±3 %) | `test_generator` (17) |
| Integration | generator → simulator → dispatcher → `output.csv`: 3 rows per request, chronological, `ASSIGN ≤ PICKUP < DROPOFF`, capacity, retries, determinism | `test_simulator` (13) |
| Model consistency | with `std = 0` the algorithm's forecast equals the simulation at every stop, in all 4 patterns | `test_simulator` |
| Analysis & GUI | metrics, retry linking, percentiles; replay positions, doors, queues | `test_metrics` (6), `test_replay` (9), `test_experiments` (3) |
| Device code | `algorithm/` and `esp32/` use nothing MicroPython lacks (static `ast` check) | `test_micropython_compat` (11) |
| Transport | device protocol, error handling, loopback and real TCP to a fake device give identical output | `test_transport` (6) |
| Hardware | the same simulation over USB, Wi-Fi and BLE to the real ESP32 gives an identical `output.csv` | `python -m tester` (9/9 runs identical) |

## Principles

- **One reason to fail.** Each negative test breaks one thing and matches the error message.
- **Positive and negative tests** for every rule: "valid passes" alone cannot catch a missing check.
- **The documents are tested.** Every number in the worked examples is asserted in code.
- **Exact where possible, statistical where not:** `std = 0` for exact runs, properties for random data.
- Floats compared with `pytest.approx`; fresh fixtures and `tmp_path` per test; the GUI logic is
  separated from drawing so it runs without a screen.
- **Test doubles:** `FixedCosts` isolates tie-breaking; `CheckingDispatcher` and `CapacityWatcher`
  observe a run from inside; a TCP server in a thread plays the ESP32.

## Bugs the tests found

| Bug | Found by |
|---|---|
| Imports depended on how pytest was launched | CI, first push |
| An idle elevator planned to leave "in the past" | `test_idle_elevator_cannot_leave_in_the_past` |
| Forecast ≠ simulation at ~2 % of stops (doors reopening not modelled) | model-consistency test |
| A late passenger boarded a full car | capacity and retry tests |
| Schema re-read on every validation (minutes per test run) | generator test run time |
| Wi-Fi 9× slower than needed (byte-by-byte reads on the board) | hardware tester |

## Not automated

GUI drawing (checked by running it and reviewing screenshots), overload beyond the building's
capacity (queues grow without bound), and the hardware runs (manual, with the board).
