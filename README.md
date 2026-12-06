# Smart Elevator Allocation (I2SE – Ex3)

A destination-dispatch elevator system: a request generator, a discrete-event simulator with a
GUI, an allocation algorithm, and an ESP32 that runs the same algorithm over Wi-Fi.

**In short:** our algorithm assigns each new passenger to the elevator where they add the least
to everyone's total travel time. In 320 paired simulations it beat a nearest-car baseline in every
condition, by 12–18 % in morning rush. On the ESP32 it makes exactly the same decisions as on the
PC.

## Tasks

| # | Task | Where |
|---|---|---|
| 1 | Repository | this repo, CI in `.github/workflows` |
| 2 | Optimization problem | [docs/01-problem-definition.md](docs/01-problem-definition.md) |
| 3 | High-level design | [docs/02-high-level-design.md](docs/02-high-level-design.md) |
| 4 | Low-level design | [docs/03-low-level-design.md](docs/03-low-level-design.md) |
| 5 | Allocation method | [docs/04-allocation-method.md](docs/04-allocation-method.md), [`algorithm/`](algorithm/) |
| 6 | Simulation parameters (JSON) | [`contract/`](contract/) – the class contract |
| 7 | Requests + generator | [`generator/`](generator/) |
| 8 | Simulator + GUI | [`simulator/`](simulator/), [`gui/`](gui/) |
| 9 | Testing strategy | [docs/05-testing-strategy.md](docs/05-testing-strategy.md), [`tests/`](tests/) |
| 10 | Output format | `output.csv`, contract §12 |
| 11 | Algorithm on the ESP32 | [`esp32/`](esp32/), [why_wifi.md](why_wifi.md) |
| 12 | Results and conclusions | [docs/06-results.md](docs/06-results.md) |

## Layout

| Folder | Content |
|---|---|
| `contract/` | class contract (schema, example config), validator of the §13 rules, CSV I/O |
| `algorithm/` | the allocation algorithm – pure logic, MicroPython-compatible |
| `generator/` | `config.json` → `requests.csv` |
| `simulator/` | `config.json` + `requests.csv` → `output.csv`; links to the ESP32 |
| `gui/` | animated replay of an `output.csv` |
| `analysis/`, `experiments/` | metrics; algorithm comparison |
| `esp32/`, `tester/` | firmware; link measurements |
| `results/` | experiment data |
| `tests/` | 120 automated tests |

## Run

Python 3.10+.

```bash
pip install -r requirements.txt
python -m generator --config contract/example.config.json --out requests.csv --pattern up_peak
python -m simulator --config contract/example.config.json --requests requests.csv --out output.csv
python -m analysis output.csv
python -m gui --config contract/example.config.json --output output.csv
pytest
```

Every command has `--help`. The ESP32 setup is in [esp32/README.md](esp32/README.md).

![GUI](docs/images/gui.png)

**GUI:** green car = doors open, light green = stopping, blue = moving, grey = idle; the number is
the passengers inside; under each name its next stops. Red dots = passengers waiting on a floor;
shaded cells = floors that elevator skips. Right: active requests (red = waiting, blue = riding).
