# 5. Testing Strategy

**Goal:** every claim the design makes is checked automatically, on every push, in a clean
environment. 106 tests, `pytest`, run by GitHub Actions (`.github/workflows/tests.yml`) in ~20 s.

## 5.1 Layers

| # | Layer | What it proves | Files (tests) |
|---|---|---|---|
| 1 | **Contract** | The schema plus the 8 rules of contract §13; every file we read or write follows the class contract | `test_contract` (11), `test_event_log` (4) |
| 2 | **Unit** | Each class in isolation: physics formulas, stops, plan, insertion, tie-breaking | `test_elevator_spec` (12), `test_stop` (5), `test_elevator_plan` (12), `test_dispatcher` (11) |
| 3 | **Statistical / property** | Generated data has the required properties, not specific values: valid, sorted, deterministic per seed, correct rate and traffic mix | `test_generator` (17) |
| 4 | **Integration** | Generator → simulator → dispatcher → `output.csv` end to end: 3 rows per request, chronological, `ASSIGN ≤ PICKUP < DROPOFF`, capacity never exceeded, retries, determinism | `test_simulator` (13) |
| 5 | **Model consistency (oracle)** | With `std = 0` the algorithm's forecast of every stop equals the simulation **exactly**, for all four traffic patterns | `test_simulator::test_forecast_matches_simulation` |
| 6 | **Analysis & GUI model** | Metrics (incl. retry linking, percentile) and the replay timeline (positions, doors, queues, active requests) | `test_metrics` (6), `test_replay` (9) |
| 7 | **Portability** | `algorithm/` contains nothing MicroPython lacks (imports, annotations, f-strings) – static `ast` check | `test_micropython_compat` (6) |
| 8 | **Hardware in the loop** *(task 11)* | Same input on PC and on the ESP32 → identical `output.csv` | planned |

## 5.2 Principles

- **One reason to fail.** Negative tests break exactly one thing in a valid input and match the error
  message (`pytest.raises(..., match=...)`), so a test passes only for the right reason. Each
  contract rule has its own negative test – deleting the rule's code makes its test fail.
- **Positive and negative.** "Valid input is accepted" and "invalid input is rejected" are separate
  tests; the first alone cannot detect a missing check.
- **Documents are tested.** Every number in the worked examples (29.12, 33.63, 31.02, 30.32, A/B
  scenario) is asserted in code, so the documents cannot silently go out of date.
- **Exact where possible, statistical where not.** `std = 0` makes runs predictable to 1e-6;
  random behaviour is checked through properties (determinism, proportions within ±3 %).
- **Floating point.** Compared with `pytest.approx`, never `==`.
- **Isolation.** Fresh fixtures per test (`config`, `specs`); `tmp_path` for files; the GUI's logic
  is separated from drawing so it can be tested without a display.
- **Test doubles.** `FixedCosts` (preset costs) isolates tie-breaking from physics;
  `CheckingDispatcher` and `CapacityWatcher` observe the run from inside without changing it.

## 5.3 Bugs these tests caught during development

| Bug | Caught by |
|---|---|
| Tests passed locally but failed in CI (`ModuleNotFoundError`): imports depended on how pytest was launched | CI, first push |
| An idle elevator was planned to leave "in the past", producing negative times | `test_idle_elevator_cannot_leave_in_the_past` |
| Forecast ≠ simulation in ~2 % of stops: doors reopening was not modelled | model-consistency test |
| A late passenger boarded a full car | `test_capacity_is_never_exceeded` / retry test |
| Validator rebuilt the schema on every call (tests took minutes) | generator tests' run time |
| GUI showed a stopping car as idle | screenshot review |

## 5.4 Not automated

- **GUI drawing** – checked by running the window and reviewing screenshots.
- **Overload** – when arrivals exceed the building's capacity, queues grow without bound and the
  insertion search slows down; scenarios are sized to stay within capacity.
- **ESP32** – the hardware-in-the-loop test of layer 8 is run manually with the board (task 11).

## 5.5 Running

```bash
pytest                                  # everything
pytest tests/test_simulator.py -k forecast   # one group
```
