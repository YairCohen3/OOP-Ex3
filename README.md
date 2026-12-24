# Smart Elevator Allocation

**Authors:** Yair Cohen, Yaari Meirovich

Passengers enter their destination floor before they get in, and the system tells them which
elevator to take. The project includes a passenger generator, a building simulator with an animated
view, the allocation algorithm, and an ESP32 board that runs the same algorithm over Wi-Fi.

## Main results

- Each new passenger gets the elevator where they add the least to everyone's total trip time.
- In 640 simulations this beat every other rule we tried: 13-77 % faster than simple rules, and
  13-16 % faster than "the elevator that picks you up first" in the morning rush.
- An optional fairness penalty makes the slowest passenger 14 % faster, for 3 % more average time.
- On the ESP32 it makes the same choices as on the PC, in under 0.25 s.

![GUI](docs/images/gui.png)

## Documents

| Document | Content |
|---|---|
| [1. The problem](docs/problem-definition.md) | what we optimize, and the rules |
| [2. High-level design](docs/HLD.md) | the main parts and how they connect |
| [3. Low-level design](docs/LLD.md) | classes and methods |
| [4. Allocation method](docs/allocation-method.md) | the algorithm, with an example |
| [5. Testing](docs/testing-strategy.md) | what we test and how |
| [6. Results](docs/results.md) | experiments and conclusions |
| [Why Wi-Fi](docs/why_wifi.md) | how we chose the link to the ESP32 |
| [ESP32 setup](docs/esp32-setup.md) | step-by-step guide for the board |
| [Class contract](docs/class-contract.he.md) | the file formats agreed in class (Hebrew) |

## How to run

Python 3.10 or newer.

```bash
pip install -r requirements.txt
python -m generator --config contract/example.config.json --out requests.csv --pattern up_peak
python -m simulator --config contract/example.config.json --requests requests.csv --out output.csv
python -m analysis output.csv
python -m gui --config contract/example.config.json --output output.csv
pytest
```

The simulator also writes `output_stops.csv` (one line per stop). Use `--algorithm` to pick another
algorithm: `fair`, `nearest`, `closest` or `round_robin`. Every command has `--help`.

## Folders

| Folder | Content |
|---|---|
| `algorithm/` | the allocation algorithm (also runs on the ESP32) |
| `simulator/` | the building simulation |
| `generator/` | creates random passengers |
| `gui/` | animated replay of a run |
| `analysis/` | metrics, algorithm comparison, charts |
| `esp32/` | board code, upload script and link tester |
| `contract/` | the class file formats and their checks |
| `docs/` | documents, images and diagram sources |
| `results/` | experiment data |
| `tests/` | 150 automatic tests |

## Reading the GUI

- Elevator color: green = doors open, light green = stopping, blue = moving, grey = idle.
- The number on an elevator is how many people are inside. Its next stops are listed under its name.
- Red dots are people waiting. Grey cells are floors that elevator does not serve.
- The panel on the right lists open requests (red = waiting, blue = riding).
