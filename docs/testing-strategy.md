# 5. Testing Strategy

We have 150 automatic tests. GitHub Actions runs them on every push (about 20 s).

## What we test

| Area | What is checked | Files |
|---|---|---|
| Contract | every class rule, and that our files match the agreed format | `test_contract`, `test_event_log` |
| Units | physics, stops, plans, all five algorithms, ties, the fairness penalty | `test_elevator_spec`, `test_stop`, `test_elevator_plan`, `test_dispatcher` |
| Fast search | gives exactly the same answer as the slow search, at every call of whole simulations, with and without the penalty | `test_fast_insertion` |
| Generator | valid and sorted output, same seed gives the same file, correct rate and mix | `test_generator` |
| Whole system | 3 lines per passenger in the right order, never too full, same seed gives the same run, duplicate ids rejected, same boarding times per person for every algorithm | `test_simulator` |
| Prediction | with fixed boarding times the algorithm predicts every stop exactly. With random times it is off by 0.27 s on average, and corrected at every stop | `test_simulator` |
| GUI and analysis | positions, doors, queues, metrics, one line per stop and never before a passenger's call | `test_replay`, `test_metrics`, `test_stops`, `test_experiments` |
| Board code | uses only what MicroPython supports | `test_micropython_compat` |
| Link | messages, errors, a real TCP connection to a fake board | `test_transport` |
| Hardware | the same simulation on the real ESP32 over USB, Wi-Fi and BLE, in light and heavy traffic, gives the same output as the PC (17/17 runs) | `python -m esp32.tester` |

## How we write tests

- **One problem per test.** We break one rule at a time and check the error message, so a test
  passes for the right reason.
- **Both directions.** Good input passes, and each broken rule fails.
- **The documents are tested.** Every number in the allocation example is checked in code.
- **Exact when possible.** With fixed boarding times we compare exact values. With random times we
  allow a small margin (±3 %).
- **Test doubles where needed:** fixed costs to test ties, and a fake board over TCP.

## Bugs we found

| Bug | Found by |
|---|---|
| tests passed on our PC but failed in CI (import path) | CI |
| an idle elevator planned to leave in the past | plan test |
| wrong prediction at 2 % of stops (doors reopening) | prediction test |
| a late passenger got into a full elevator | capacity test |
| Wi-Fi was 9 times slower than needed (the board read one byte at a time) | hardware tester |
| duplicate request ids were accepted | review → `test_duplicate_request_ids_are_rejected` |
| boarding times depended on the order of events, so algorithms got different times | review → `test_same_passenger_same_boarding_times_for_every_algorithm` |
| no 1 ms margin when choosing a route (risky with the ESP32's numbers) | review → `test_route_choice_ignores_differences_below_epsilon` |
| a passenger left at a full car called again at once, into the same car | while fixing the bug above |
| an empty or unfinished `output.csv` crashed the metrics and the GUI | review → `test_empty_output_does_not_crash`, `test_replay_of_incomplete_output` |
| the stops file listed a passenger under a stop that began before their call | comparison with a classmate → `test_late_boarder_gets_a_line_at_their_own_time` |
| the fast fairness search ignored passengers before the new stop | `test_fast_search_with_fairness_equals_reference` |

## Checked by hand

The GUI drawing (screenshots), traffic above what the building can handle, and the hardware runs.
