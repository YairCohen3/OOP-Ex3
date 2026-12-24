# 5. Testing Strategy

We have 199 automatic tests. GitHub Actions runs them on every push (about 40 s). On top of that, a
validation sweep checks 1,334 full runs from the outside (see below).

## What we test

| Area | What is checked | Files |
|---|---|---|
| Contract | every class rule, and that our files match the agreed format | `test_contract`, `test_event_log` |
| Units | physics, stops, plans, all five algorithms, ties, the fairness penalty | `test_elevator_spec`, `test_stop`, `test_elevator_plan`, `test_dispatcher` |
| Fast search | gives exactly the same answer as the slow search, at every call of whole simulations, with and without the penalty | `test_fast_insertion` |
| Generator | valid and sorted output, same seed gives the same file, correct rate and mix | `test_generator` |
| Whole system | 3 lines per passenger in the right order, never too full, same seed gives the same run, duplicate ids rejected, same boarding times per person for every algorithm | `test_simulator` |
| Prediction | with fixed boarding times the algorithm predicts every stop exactly. With random times it is off by 0.29 s on average, and corrected at every stop | `test_simulator` |
| GUI and analysis | positions, doors, queues, metrics, one line per stop and never before a passenger's call | `test_replay`, `test_metrics`, `test_stops`, `test_experiments` |
| Whole runs, from outside | every rule and the physics, read from the output files only, in 4 buildings, 4 patterns and 5 edge cases. Also checks that the checker catches 7 kinds of broken output | `test_invariants` |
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
| a rider stayed in when the doors opened on their floor (the stop was added later for someone else) and rode on, once for 171 s | validation sweep → `test_rider_gets_off_at_an_earlier_stop_on_their_floor` |

## Validation sweep

`python -m analysis.validate` creates many request files, runs them with Insertion and Fair
insertion, and checks every output file with an independent checker (`analysis/validate.py`). The
checker reads only the config, `requests.csv` and `output.csv`. It does not use the simulator's own
data.

**What it checks for every run:**

- every row follows the contract, and keeps its request's floors
- every passenger is assigned at their call time, picked up at their floor and dropped at their
  destination, in that order, by one elevator that serves both floors
- no ride is faster than the physics allows, and no elevator moves faster than its speed
- no elevator is ever over capacity, and every elevator is empty at the end
- the stops file lists every pickup and drop-off exactly once, never before a passenger's call

**What we ran:** 1,334 runs with 390,384 passengers.

- The example building: 4 patterns, 6 loads (2-20 calls per minute), 20 seeds.
- Three changed buildings: tiny cars (2 people), a third elevator, and slow, very random boarding.
- Edge cases: one passenger, 60 people at once in the lobby, a call on every floor at once, trips
  only one elevator can serve, the same trip 30 times, a two-hour run, and 30 calls per minute.

**Result:** 0 errors. Every passenger arrived at their floor. The full table is in
[results/validation/summary.md](../results/validation/summary.md).

**Are the times reasonable?** (example building, Insertion, worst over 80 runs per load)

| Load (/min) | Mean total | Worst passenger | Notes |
|---|---|---|---|
| 2 | 40 s | 263 s | |
| 4 | 58 s | 369 s | |
| 8 | 103 s | 816 s | near the limit of two elevators. With Fair insertion the worst is 589 s |
| 12 | 165 s | 1081 s | over the limit: queues start to grow |
| 16-20 | 260-384 s | 1799-2246 s | overloaded: late passengers take up to 3.7 times longer than early ones |

The times grow smoothly with the load, and a third elevator cuts the mean at 12 calls per minute
from 165 s to 78 s. The very long worst cases come only from loads the building cannot handle.

**Allowed behavior we count but do not treat as an error:** the assigned car sometimes stops at a
passenger's floor on its way in the other direction, and picks them up on the way back (0.9 % of
passengers at 4 calls per minute, 4 % at 8). Picking them up earlier would make them ride away from
their floor and back, and arrive at the same time.

## Checked by hand

The GUI drawing (screenshots), traffic above what the building can handle, and the hardware runs.
