# 5. Testing Strategy

**137 automatic tests** run on every push (GitHub Actions, about 10 s).

## What we test

| Level | What it checks | Files |
|---|---|---|
| Contract | every class rule; our files match the agreed format exactly | `test_contract`, `test_event_log` |
| Units | physics, stops, plans, the algorithms and baselines, ties | `test_elevator_spec`, `test_stop`, `test_elevator_plan`, `test_dispatcher` |
| Fast search | the fast insertion search gives exactly the same answer as the plain one, at every request of whole simulations (also with small cars) | `test_fast_insertion` |
| Generator | valid, sorted, same seed → same file, right rate and traffic mix | `test_generator` |
| Whole system | 3 rows per passenger, right order, never over capacity, same seed → same run, duplicate ids rejected, same random draw per passenger for every algorithm | `test_simulator` |
| Prediction | with fixed boarding times, the algorithm predicts **every** stop exactly; with random ones the error is 0.27 s on average (0.73 s p95) and corrected at every stop | `test_simulator` |
| GUI and analysis | positions, doors, queues, metrics, one line per stop | `test_replay`, `test_metrics`, `test_stops`, `test_experiments` |
| Board code | only what MicroPython supports | `test_micropython_compat` |
| Link | messages, errors, a real TCP connection to a fake board | `test_transport` |
| Hardware | same simulation on the real ESP32 over USB, Wi-Fi and BLE → identical output (9/9) | `python -m tester` |

## How we write tests

- **Break one thing at a time** and check the error message, so a test passes only for the right
  reason.
- **Both directions:** "valid input passes" and "each broken rule fails".
- **The documents are tested:** every number in the examples is checked in code.
- **Exact when possible** (fixed boarding times), **statistical when random** (proportions ±3 %).
- **Fakes** where needed: fixed costs to test ties, a fake board on TCP.

## Bugs the tests found

| Bug | Found by |
|---|---|
| tests passed locally but not in CI (import path) | CI |
| an idle elevator planned to leave in the past | plan test |
| prediction wrong at 2 % of stops (doors reopening) | prediction test |
| a late passenger boarded a full elevator | capacity test |
| Wi-Fi 9× slower than needed (byte-by-byte reading on the board) | hardware tester |
| duplicate request ids accepted silently | external review → `test_duplicate_request_ids_are_rejected` |
| boarding times depended on the order of events, so the two algorithms got different random times | external review → `test_same_passenger_same_boarding_times_for_every_algorithm` |
| no tie tolerance when choosing a route inside an elevator (float32 risk on the ESP32) | external review → `test_route_choice_ignores_differences_below_epsilon` |
| a passenger left at a full car called again at once, into the same full car | fixing the item above |
| empty or incomplete `output.csv` crashed the metrics and the GUI | external review → `test_empty_output_does_not_crash`, `test_replay_of_incomplete_output` |

## Checked by hand

The GUI drawing (screenshots), overload beyond the building's capacity, and the hardware runs.
