# 6. Results and Conclusions

**Our algorithm (Insertion) beat the baseline (Nearest) in all 16 test conditions** – by
**12–18 % in morning rush**, and 3–6 % when trips cannot be grouped or the building is overloaded.

## The experiment

- 2 algorithms × 4 traffic patterns × 4 loads (4, 8, 12, 16 calls per minute) × 10 random seeds,
  30 minutes each: **320 simulations**.
- For each pattern, load and seed, both algorithms get **the same passengers and the same random
  boarding times**, so any difference comes from the algorithm.

Run it with `python -m experiments run`, then `analyze` and `plot`. Data:
[runs.csv](../results/experiments/runs.csv), all tables: [summary.md](../results/experiments/summary.md).

## Average total time

![Load curves](images/exp_load_curves.png)

How much lower Insertion is (seeds won out of 10). **Bold** = statistically clear (95 % confidence):

| Pattern | 4 /min | 8 /min | 12 /min | 16 /min |
|---|---|---|---|---|
| `up_peak` | **11.8 %** (10) | **18.2 %** (10) | **15.1 %** (10) | 3.4 % (8) |
| `down_peak` | 2.6 % (8) | **3.2 %** (8) | **4.1 %** (9) | **3.9 %** (9) |
| `lunch` | **6.0 %** (9) | **7.1 %** (10) | **8.3 %** (10) | **5.9 %** (8) |
| `interfloor` | **2.6 %** (8) | **4.2 %** (7) | **5.2 %** (9) | **3.4 %** (9) |

## Is it fair?

![Paired gains](images/exp_paired_gain.png)

- **The slowest 5 % of passengers** also do better, by up to 22 %.
- **The single slowest passenger** sometimes does better, sometimes worse. Minimizing the total
  does not protect the worst case.

## Conclusions

1. **The gain comes from grouping.** In morning rush many people go from the lobby to a few
   floors, so joining an existing stop costs almost nothing.
2. **Little to group, little to gain** in `down_peak` and `interfloor`.
3. **Overload hides the difference.** Two elevators handle about 8–12 calls per minute here; above
   that, every algorithm is slow.
4. **Most passengers gain**, but protecting the worst case needs an extra rule.
5. **No elevator ever arrived full** in 320 runs.
6. **The predictions are exact**, so we compare decisions, not prediction errors.
7. **On the ESP32 the algorithm made exactly the same decisions** (9/9 runs). Computation there
   (~150 ms on average) takes much longer than the Wi-Fi link (~9 ms). See [why_wifi.md](why_wifi.md).

## What we would do next

- Test more elevators and other buildings.
- Add a penalty for very long waits.
- Send idle elevators back to the lobby in the morning.
- Make the calculation faster on the board.
- Raise the contract gaps with the class (see the low-level design).
