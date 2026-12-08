# 6. Results and Conclusions

**On average, our algorithm (Insertion) beat the baseline (Nearest) in all 16 test conditions** –
clearly (95 % confidence) in 13 of them. It gained **13–16 % in morning rush** at normal loads, and
3–6 % when trips cannot be grouped or the building is overloaded. Run by run it won 139 of 160 pairs.

## The experiment

- 2 algorithms × 4 traffic patterns × 4 loads (4, 8, 12, 16 calls per minute) × 10 random seeds,
  30 minutes each: **320 simulations**.
- For each pattern, load and seed, both algorithms get **the same passengers**, and each passenger
  gets **the same random draw** for boarding and exit (every passenger has their own random stream,
  so the order of events does not change it). A passenger who rides a different elevator under the
  two algorithms gets that elevator's boarding parameters.
- Both algorithms use the same physics and the same stop ordering inside an elevator; they differ
  only in **which elevator** they choose.

Run it with `python -m experiments run`, then `analyze` and `plot`. Data:
[runs.csv](../results/experiments/runs.csv), all tables: [summary.md](../results/experiments/summary.md).

## Average total time

![Load curves](images/exp_load_curves.png)

How much lower Insertion is (seeds won out of 10). **Bold** = clear at 95 % confidence:

| Pattern | 4 /min | 8 /min | 12 /min | 16 /min |
|---|---|---|---|---|
| `up_peak` | **12.8 %** (9) | **15.8 %** (10) | **15.0 %** (10) | 4.0 % (7) |
| `down_peak` | **3.5 %** (8) | 3.1 % (7) | **3.7 %** (8) | **4.7 %** (10) |
| `lunch` | **7.1 %** (10) | **9.0 %** (10) | **7.4 %** (9) | **5.2 %** (8) |
| `interfloor` | **2.8 %** (9) | **5.8 %** (10) | 3.0 % (6) | **2.4 %** (8) |

## Is it fair?

![Paired gains](images/exp_paired_gain.png)

- **The slowest 5 % of passengers** do better on average in all 16 conditions (up to 20 %),
  clearly in 11.
- **The single slowest passenger** is better on average in 12 conditions and worse in 4; it is
  never clearly worse, but minimizing the total does not protect the worst case.

## Conclusions

1. **The gain comes from grouping.** In morning rush many people go from the lobby to a few
   floors, so joining an existing stop costs almost nothing.
2. **Little to group, little to gain** in `down_peak` and `interfloor`.
3. **Overload hides the difference.** Two elevators handle about 8–12 calls per minute here; above
   that, both algorithms are slow.
4. **Most passengers gain**, but protecting the worst case needs an extra rule.
5. **Predictions.** With fixed boarding times the algorithm predicts every stop exactly (tested).
   With random ones its prediction of when the doors close is off by 0.27 s on average (0.73 s for
   the slowest 5 %, 3.1 s at most), and each elevator report corrects it.
6. **No elevator arrived full** in 320 runs – by design: elevators plan their stops with the same
   capacity rule as the algorithm.
7. **On the ESP32** the algorithm made exactly the same decisions as the PC in 9 of 9 runs, each
   10 minutes of `lunch` at 10 calls per minute. Computation there (~150 ms on average, 1.5 s at
   most) took much longer than the Wi-Fi link (~9 ms) – see [why_wifi.md](why_wifi.md). We did
   not measure the board under heavier traffic, where queues and computing time grow.

## What we would do next

- Measure and speed up the calculation on the board under heavy traffic.
- Compare with a classic baseline (e.g. collective control) and test more elevators.
- Add a penalty for very long waits; send idle elevators back to the lobby in the morning.
- Raise the contract gaps with the class (see the low-level design).
