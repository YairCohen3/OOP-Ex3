# 6. Results and Conclusions

**Question:** does the insertion algorithm (minimize the added total time of *everyone*) beat the
nearest-car baseline (minimize the *new* passenger's wait), where, and at what cost?

**Answer:** yes – it lowers the mean total time in **all 16 conditions** (significantly in 14),
by **12–18 % in morning up-peak** traffic, where destination dispatch can group passengers. The
gain shrinks to 3–6 % when the building is saturated or trips cannot be grouped. The 95th
percentile improves too; the single worst passenger does not change systematically.

## 6.1 Experiment

| | |
|---|---|
| Building | `contract/example.config.json`: floors −2…20, E1 (all floors), E2 (express: 0 and 10–20) |
| Algorithms | `InsertionDispatcher` vs. `NearestDispatcher` – same routing, same physics (LLD 3.2) |
| Traffic | 4 patterns (`up_peak`, `down_peak`, `lunch`, `interfloor`) × 4 loads (4, 8, 12, 16 requests/min) |
| Repetitions | 10 seeds per condition; 30 simulated minutes per run → **320 runs** |
| Pairing | For each pattern, load and seed, **both algorithms run on the same requests and the same boarding-time draws**; differences are due to the algorithm only |
| Statistic | Mean of the 10 paired relative differences, 95 % CI (t-distribution, 9 d.f.), wins out of 10 |

Reproduce: `python -m experiments run` → `analyze` → `plot`. All runs:
[`results/experiments/runs.csv`](../results/experiments/runs.csv); full tables (mean, p95, max,
waiting): [`results/experiments/summary.md`](../results/experiments/summary.md).

## 6.2 Mean total time (the objective)

![Load curves](images/exp_load_curves.png)

| Pattern | 4 /min | 8 /min | 12 /min | 16 /min |
|---|---|---|---|---|
| `up_peak` | **+11.8 %** (10/10) | **+18.2 %** (10/10) | **+15.1 %** (10/10) | +3.4 % (8/10) |
| `down_peak` | +2.6 % (8/10) | **+3.2 %** (8/10) | **+4.1 %** (9/10) | **+3.9 %** (9/10) |
| `lunch` | **+6.0 %** (9/10) | **+7.1 %** (10/10) | **+8.3 %** (10/10) | **+5.9 %** (8/10) |
| `interfloor` | **+2.6 %** (8/10) | **+4.2 %** (7/10) | **+5.2 %** (9/10) | **+3.4 %** (9/10) |

Insertion lower than Nearest by this much (wins out of 10 seeds). **Bold** = the 95 % CI excludes 0.
Overall Insertion won **142 of 160** paired runs.

## 6.3 Fairness: p95 and maximum

![Paired gains](images/exp_paired_gain.png)

- **p95 total time:** better in all 16 conditions on average (up to **+22 %** in `up_peak`,
  8/min), significantly in 9; never significantly worse.
- **Maximum total time:** no consistent direction – 12 conditions better, 4 worse on average,
  and the confidence intervals are wide (one passenger per run). Minimizing the *sum* does not
  protect the single worst passenger. The single-run observation made while building the GUI (max
  645 s vs. 407 s) was an extreme case, not the rule.

## 6.4 Conclusions

1. **The objective works where the design says it should.** The largest gain is `up_peak`
   (12–18 %): many passengers share a source and few destinations, so adding a passenger to an
   existing stop costs almost nothing and Insertion groups them. This confirms the hypothesis from
   the generator design (task 7).
2. **Less to gain when trips cannot be grouped.** `interfloor` and `down_peak` (one destination
   but many sources, each needing its own stop) give 3–5 %.
3. **Saturation erases differences.** Times grow super-linearly with load; at 16/min every car is
   always busy and both algorithms are limited by capacity (`up_peak`: 236 s vs. 244 s). Two
   elevators handle roughly 8–12 requests/min in this building before waiting explodes;
   `interfloor` saturates first.
4. **Everyone gains, not just the average** – the p95 improves with the mean. The worst single
   passenger is not protected: a fairness term (e.g. a penalty for waits above a threshold)
   would be needed for that.
5. **Capacity-aware planning works.** In 320 runs no passenger was ever left behind (0 retries),
   so no elevator ever arrived full.
6. **The model is exact.** With deterministic boarding the algorithm's forecast equals the
   simulation at every stop (tests), so differences between algorithms come from decisions, not
   from forecasting errors.

## 6.5 Embedded implementation (task 11)

- The same algorithm on the ESP32-C6 made **identical decisions** to the PC in 9/9 runs, despite
  single-precision floats – thanks to the `EPSILON` tie rule.
- Wi-Fi was chosen over BLE and USB after measuring all three: [`why_wifi.md`](../why_wifi.md).
- On the board the algorithm takes ~150 ms per message on average (p95 ~665 ms), about 130× the
  PC; it dominates the round trip and is the first thing to optimize.

## 6.6 Limits and next steps

| Limit | Next step |
|---|---|
| One building (2 elevators) | Repeat with more elevators and other floor layouts |
| Worst-case passenger not protected | Add a waiting-time penalty to the cost |
| Idle elevators stay where they are (seen in the GUI) | Park idle cars at the lobby in `up_peak` – an elevator-side policy, since the contract lets the dispatcher only choose a car |
| Greedy, final assignments | Compare with an offline lower bound on small instances |
| Slow on the device under long queues | Incremental timelines instead of recomputing every candidate; times relative to `now` for float32 accuracy |
| Contract gaps (retry ids, draw order, passenger weight) | Raise with the class (LLD 3.6) |
