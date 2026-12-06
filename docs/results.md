# 6. Results and Conclusions

**Question:** does Insertion (minimize the added total time of everyone) beat Nearest (minimize the
new passenger's wait)?

**Answer:** yes. It lowered the mean total time in all 16 conditions (significantly in 14), by
**12–18 % in morning up-peak**. The gain drops to 3–6 % when trips cannot be grouped or the
building is saturated.

## Experiment

- Building: `contract/example.config.json` (floors −2…20; E1 all floors, E2 express 0 and 10–20).
- 2 algorithms × 4 patterns × 4 loads (4, 8, 12, 16 requests/min) × 10 seeds, 30 minutes each:
  **320 runs**.
- **Paired:** for each pattern, load and seed both algorithms get the same requests and the same
  boarding-time draws, so differences come from the algorithm only.
- We report the mean of the 10 paired relative differences, its 95 % CI (t, 9 d.f.) and the number
  of wins.

Reproduce: `python -m experiments run`, then `analyze` and `plot`. Data:
[`runs.csv`](../results/experiments/runs.csv), full tables: [`summary.md`](../results/experiments/summary.md).

## Mean total time

![Load curves](images/exp_load_curves.png)

Insertion lower than Nearest by (wins out of 10); **bold** = CI excludes 0:

| Pattern | 4 /min | 8 /min | 12 /min | 16 /min |
|---|---|---|---|---|
| `up_peak` | **+11.8 %** (10) | **+18.2 %** (10) | **+15.1 %** (10) | +3.4 % (8) |
| `down_peak` | +2.6 % (8) | **+3.2 %** (8) | **+4.1 %** (9) | **+3.9 %** (9) |
| `lunch` | **+6.0 %** (9) | **+7.1 %** (10) | **+8.3 %** (10) | **+5.9 %** (8) |
| `interfloor` | **+2.6 %** (8) | **+4.2 %** (7) | **+5.2 %** (9) | **+3.4 %** (9) |

Insertion won 142 of 160 paired runs.

## Fairness

![Paired gains](images/exp_paired_gain.png)

- **p95:** better in all 16 conditions on average (up to +22 %), significantly in 9, never
  significantly worse.
- **Maximum:** no consistent direction (12 better, 4 worse, wide CIs). Minimizing the sum does not
  protect the single worst passenger.

## Conclusions

1. **Grouping is where the gain comes from.** `up_peak` (one source, few destinations) gains the
   most: joining an existing stop costs almost nothing.
2. **Little to group, little to gain:** `down_peak` and `interfloor` give 3–5 %.
3. **Saturation hides the difference.** Times grow super-linearly; with two elevators this building
   handles about 8–12 requests/min, `interfloor` saturating first.
4. **Most passengers gain, not only the average** (p95), but the worst case needs an explicit
   fairness term.
5. **Capacity-aware planning works:** 0 passengers left behind in 320 runs.
6. **The model is exact:** with deterministic boarding the forecast equals the simulation, so the
   comparison measures decisions, not forecasting errors.
7. **On the ESP32** the same code made identical decisions (9/9 runs) despite single-precision
   floats, thanks to `EPSILON`. The link is Wi-Fi ([`why_wifi.md`](../why_wifi.md)). The board takes
   ~150 ms per message on average (p95 ~665 ms), so computation, not the link, dominates.

## Limits and next steps

| Limit | Next step |
|---|---|
| One building with two elevators | more elevators and layouts |
| Worst passenger not protected | penalty for long waits in the cost |
| Idle cars stay where they stop | park at the lobby in `up_peak` (an elevator-side policy) |
| Greedy, final assignments | compare with an offline bound on small cases |
| Slow on the board with long queues | incremental timelines; times relative to `now` for float32 |
| Contract gaps | raise with the class (see LLD) |
