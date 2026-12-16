# 5. Testing Strategy

**137 automatic tests** run on every push (GitHub Actions, about 10 s).

## What we test

| Level | What it checks | Files |
|---|---|---|
| Contract | every class rule; our files match the agreed format | `test_contract`, `test_event_log` |
| Units | physics, stops, plans, all four algorithms, ties | `test_elevator_spec`, `test_stop`, `test_elevator_plan`, `test_dispatcher` |
| Fast search | gives exactly the same answer as the slow way, at every call of whole simulations | `test_fast_insertion` |
| Generator | valid, sorted, same seed → same file, right rate and mix | `test_generator` |
| Whole system | 3 lines per passenger in the right order, never too full, same seed → same run, repeated ids rejected, same random times per person for every algorithm | `test_simulator` |
| Prediction | with fixed boarding times the algorithm predicts **every** stop exactly; with random ones it is off by 0.27 s on average and fixed at every stop | `test_simulator` |
| GUI and analysis | positions, doors, queues, metrics, one line per stop | `test_replay`, `test_metrics`, `test_stops`, `test_experiments` |
| Board code | uses only what MicroPython supports | `test_micropython_compat` |
| Link | messages, errors, a real TCP connection to a fake board | `test_transport` |
| Hardware | the same simulation on the real ESP32 over USB, Wi-Fi and BLE, light and heavy traffic → the same output (17/17 runs) | `python -m esp32.tester` |

## How we write tests

- **Break one thing at a time** and check the error message, so a test passes for the right reason.
- **Both ways:** good input passes, and each broken rule fails.
- **The documents are tested:** every number in the examples is checked in code.
- **Exact when we can** (fixed boarding times), **within a margin when random** (±3 %).
- **Fakes** where needed: fixed costs to test ties, a fake board over TCP.

## Bugs the tests found

| Bug | Found by |
|---|---|
| tests passed on our PC but not in CI (import path) | CI |
| an idle elevator planned to leave in the past | plan test |
| wrong prediction at 2 % of stops (doors reopening) | prediction test |
| a late passenger got into a full elevator | capacity test |
| Wi-Fi 9× slower than needed (the board read one byte at a time) | hardware tester |
| repeated request ids were accepted | review → `test_duplicate_request_ids_are_rejected` |
| random boarding times depended on the order of events, so the algorithms got different times | review → `test_same_passenger_same_boarding_times_for_every_algorithm` |
| no 1 ms margin when choosing a route (risky with the ESP32's numbers) | review → `test_route_choice_ignores_differences_below_epsilon` |
| a passenger left at a full car called again at once, into the same car | fixing the bug above |
| an empty or unfinished `output.csv` crashed the metrics and the GUI | review → `test_empty_output_does_not_crash`, `test_replay_of_incomplete_output` |

## Checked by hand

The GUI drawing (screenshots), more traffic than the building can handle, and the hardware runs.
