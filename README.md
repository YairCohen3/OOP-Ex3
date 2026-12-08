# Smart Elevator Allocation

A destination-dispatch elevator system: a request generator, a simulator with a GUI, an allocation
algorithm, and an ESP32 that runs the same algorithm over Wi-Fi.

**In short:** our algorithm gives each new passenger to the elevator where they add the least to
everyone's total travel time. In 640 simulations it beat every baseline on average in every tested
condition – 13–77 % better than classic rules, and 13–16 % better than a smart nearest-elevator rule
in morning rush. On the ESP32 it makes the same decisions as on the PC, in under 0.25 s.

![GUI](docs/images/gui.png)

## Documents

| | |
|---|---|
| [The problem](docs/problem-definition.md) | what we optimize, rules, formulas |
| [High-level design](docs/HLD.md) | components and how they talk |
| [Low-level design](docs/LLD.md) | classes and methods |
| [Allocation method](docs/allocation-method.md) | the algorithm, with an example |
| [Testing](docs/testing-strategy.md) | what we test and how |
| [Results](docs/results.md) | experiments and conclusions |
| [Why Wi-Fi](docs/why_wifi.md) | choosing the link to the ESP32 |
| [ESP32 setup](docs/esp32-setup.md) | step-by-step guide for the board |
| [Class contract](docs/class-contract.he.md) | the shared formats agreed in class (Hebrew) |

## Run

Python 3.10 or newer.

```bash
pip install -r requirements.txt
python -m generator --config contract/example.config.json --out requests.csv --pattern up_peak
python -m simulator --config contract/example.config.json --requests requests.csv --out output.csv   # also writes output_stops.csv
python -m analysis output.csv                       # metrics
python -m gui --config contract/example.config.json --output output.csv
pytest
```

Every command has `--help`.

## Folders

| Folder | Content |
|---|---|
| `algorithm/` | the allocation algorithm (also runs on the ESP32) |
| `simulator/` | the building simulation |
| `generator/` | creates passengers |
| `gui/` | animated replay |
| `analysis/`, `experiments/` | metrics and algorithm comparison |
| `esp32/`, `tester/` | board code and link measurements |
| `contract/` | the class's JSON schema, example and checks |
| `docs/` | documents, images and diagram sources |
| `results/` | experiment data |
| `tests/` | 137 automatic tests |

**GUI colours:** green = doors open, light green = stopping, blue = moving, grey = idle; the number
is the passengers inside, and under each name its next stops. Red dots = people waiting; grey cells
= floors that elevator skips. On the right: active requests (red = waiting, blue = riding).
