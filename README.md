# Smart Elevator Allocation System (I2SE – Ex3)

End-to-end design of a smart elevator allocation system with **destination dispatch**:
a request generator, a discrete-event simulator with a GUI, an allocation algorithm,
and an ESP32 microcontroller that runs the same algorithm and talks to the simulator over WiFi.

## Repository layout

| Path | Contents |
|---|---|
| `contract/` | The class-wide JSON contract: schema, example config, validator for the rules the schema can't express |
| `docs/` | Design documents (problem definition, HLD, LLD, allocation method, testing strategy, results) |
| `algorithm/` | The allocation algorithm: pure logic, no I/O, MicroPython-compatible so the same code runs on the ESP32 |
| `generator/` | Time-based request generator: `config.json` → `requests.csv` |
| `simulator/` | Discrete-event building simulator: `config.json` + `requests.csv` → `output.csv` |
| `gui/` | Replays an `output.csv` as an animation |
| `analysis/` | Metrics from `output.csv` and comparison of algorithms |
| `esp32/` | MicroPython firmware: WiFi server that runs the algorithm on the device |
| `tests/` | Automated tests (pytest) |
| `results/` | Simulation outputs and comparisons |

## Assignment tasks

| # | Task | Where | Status |
|---|---|---|---|
| 1 | Construct a repo | this repo | ✅ |
| 2 | Define the optimization problem | [`docs/01-problem-definition.md`](docs/01-problem-definition.md) | ✅ |
| 3 | High-level design | [`docs/02-high-level-design.md`](docs/02-high-level-design.md) | ✅ |
| 4 | Low-level design | [`docs/03-low-level-design.md`](docs/03-low-level-design.md) | ✅ |
| 5 | Allocation method | [`docs/04-allocation-method.md`](docs/04-allocation-method.md), [`algorithm/`](algorithm/) | ✅ |
| 6 | Simulation parameters (JSON) | [`contract/`](contract/) | ✅ agreed by the class |
| 7 | Request list + auto-generator | [`generator/`](generator/) – `python -m generator --help` | ✅ |
| 8 | Simulator + GUI | [`simulator/`](simulator/), [`gui/`](gui/) | ✅ |
| 9 | Testing strategy | [`docs/05-testing-strategy.md`](docs/05-testing-strategy.md), [`tests/`](tests/) | ✅ |
| 10 | Simulator output format | [`contract/CONTRACT.he.md`](contract/CONTRACT.he.md) §12 | ✅ agreed by the class |
| 11 | Allocation on ESP32 | [`esp32/`](esp32/), transport choice: [`why_wifi.md`](why_wifi.md) | ✅ |
| 12 | Conclusions | [`docs/06-results.md`](docs/06-results.md) – `python -m experiments` | ✅ |

## Requirements

- Python 3.10+
- `pip install -r requirements.txt`
- For the ESP32: MicroPython firmware and `mpremote`

## Quick start

```bash
pip install -r requirements.txt
python -m generator --config contract/example.config.json --out requests.csv --pattern up_peak
python -m simulator --config contract/example.config.json --requests requests.csv --out output.csv --algorithm insertion
python -m analysis output.csv            # metrics; pass several files to compare
python -m gui --config contract/example.config.json --output output.csv   # animated replay
```

![GUI replay](docs/images/gui.png)

Car colours: green = doors open, light green = at a stop with doors opening/closing, blue = moving,
grey = idle. The number is the passengers inside; under each elevator's name: its next stops. Red dots
= passengers waiting on that floor; shaded cells = floors that elevator skips. Right panel: every
active request (red = waiting, blue = riding) with its age.

## Running the tests

```bash
pytest
```
