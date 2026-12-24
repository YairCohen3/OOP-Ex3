# Smart Elevator Allocation

**Authors:** Yair Cohen, Yaari Meirovich

Passengers type their destination before they get in, and the system tells them which elevator to
take. This project has a passenger generator, a building simulator with an animated view, the
algorithm that picks the elevator, and an ESP32 board that runs the same algorithm over Wi-Fi.

**In short:** each new passenger gets the elevator where they add the least to everyone's total
trip time. In 640 simulations this beat every other rule we tried: 13–77 % faster than simple
rules, and 13–16 % faster than "the elevator that picks you up first" in the morning rush. An
optional fairness penalty makes the slowest passenger 14 % faster for 3 % more average time. On the
ESP32 it makes the same choices as on the PC, in under 0.25 s.

![GUI](docs/images/gui.png)

## Documents

| | |
|---|---|
| [The problem](docs/problem-definition.md) | what we try to improve, and the rules |
| [High-level design](docs/HLD.md) | the main parts and how they talk |
| [Low-level design](docs/LLD.md) | classes and methods |
| [Allocation method](docs/allocation-method.md) | the algorithm, with an example |
| [Testing](docs/testing-strategy.md) | what we test and how |
| [Results](docs/results.md) | experiments and conclusions |
| [Why Wi-Fi](docs/why_wifi.md) | how we chose the link to the ESP32 |
| [ESP32 setup](docs/esp32-setup.md) | step-by-step guide for the board |
| [Class contract](docs/class-contract.he.md) | the file formats agreed in class (Hebrew) |

## Run

Python 3.10 or newer.

```bash
pip install -r requirements.txt
python -m generator --config contract/example.config.json --out requests.csv --pattern up_peak
python -m simulator --config contract/example.config.json --requests requests.csv --out output.csv   # also writes output_stops.csv
python -m simulator ... --algorithm fair            # with the fairness penalty (also nearest, closest, round_robin)
python -m analysis output.csv                       # metrics
python -m gui --config contract/example.config.json --output output.csv
pytest
```

Every command has `--help`.

## Folders

| Folder | Content |
|---|---|
| `algorithm/` | the algorithm (also runs on the ESP32) |
| `simulator/` | the building simulation |
| `generator/` | creates passengers |
| `gui/` | animated replay |
| `analysis/` | metrics, comparing algorithms, charts |
| `esp32/` | board code, upload and link tester |
| `contract/` | the class's file formats and their checks |
| `docs/` | documents, images and diagram sources |
| `results/` | experiment data |
| `tests/` | 150 automatic tests |

**Reading the GUI:** green = doors open, light green = stopping, blue = moving, grey = idle. The
number is how many people are inside; under each name are its next stops. Red dots = people
waiting; grey cells = floors that elevator skips. On the right: open requests (red = waiting,
blue = riding).
