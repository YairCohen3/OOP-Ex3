# 6. Results and Conclusions

## Summary

- Our algorithm (Insertion) had the lowest average total time in all 16 test conditions.
- Against the two simple rules it won all 320 paired runs, with 13-77 % less total time.
- Against the strongest rule, Nearest, it saved 13-16 % in the morning rush at normal traffic, and
  1-9 % in the other patterns.
- A small fairness penalty makes the slowest passenger 14 % faster, for 3 % more average time.
- On the ESP32 it makes the same choices as on the PC, in under 0.25 s even in heavy traffic.

## The experiment

- 4 algorithms × 4 traffic patterns × 4 traffic levels (4, 8, 12, 16 calls per minute) × 10 random
  seeds, 30 minutes each: 640 simulations.
- For each pattern, level and seed, all algorithms get the same passengers, and each person takes
  the same time to get in and out.
- All algorithms use the same physics and the same stop order. Only the chosen elevator differs.

| Algorithm | Chooses the elevator that... |
|---|---|
| **Insertion** (ours) | adds the least to everyone's total time |
| Nearest | picks up the new passenger first |
| Closest car (classic) | is the fewest floors away, whatever it is doing |
| Round-robin (classic) | is next in turn |

To run it: `python -m analysis.experiments run`, then `analyze` and `plot`. The raw data is in
[runs.csv](../results/experiments/runs.csv), and all tables are in
[summary.md](../results/experiments/summary.md).

## Average total time

![Load curves](images/exp_load_curves.png)

**Against the simple rules,** Insertion won all 160 pairs against each one. Its total time was
13-60 % lower than Round-robin and 30-77 % lower than Closest car. The gap grows with traffic.

**Against Nearest** (in brackets: seeds won out of 10; bold = a clear win at 95 % confidence):

| Pattern | 4 /min | 8 /min | 12 /min | 16 /min |
|---|---|---|---|---|
| `up_peak` | **12.8 %** (9) | **16.1 %** (10) | **14.7 %** (10) | 3.9 % (7) |
| `down_peak` | **3.5 %** (8) | 3.1 % (7) | **3.7 %** (8) | **4.9 %** (10) |
| `lunch` | **7.1 %** (10) | **9.1 %** (10) | **7.6 %** (9) | **5.7 %** (8) |
| `interfloor` | **2.8 %** (9) | **5.7 %** (10) | 3.1 % (6) | 1.2 % (8) |

## Fairness

![Paired gains](images/exp_paired_gain.png)

Compared with Nearest, the slowest 5 % of passengers do better in all 16 conditions (up to 19 %),
clearly in 10. The single slowest passenger does better in 14 conditions and worse in 2 (never
clearly worse). Still, lowering the total does not protect the worst case.

In one run, a passenger going from floor 1 to 17 (about 23 s direct) rode for 221 s, because every
extra stop on the way saved time for others. To fix this we added a penalty for arriving much
later than due (Fair insertion, see the [allocation method](allocation-method.md)). We ran it with
λ = 0, 0.01, 0.03, 0.1 and 0.3 on the same 160 scenarios: 800 more simulations
(`python -m analysis.experiments fairness`).

![Fairness trade-off](images/exp_fairness.png)

Change compared with λ = 0, paired by scenario:

| λ | Average total | Slowest passenger | Standard deviation | Slowest 5 % |
|---|---|---|---|---|
| 0.01 | 3.3 % worse | **14.5 % better** | 6.2 % better | 1.4 % better |
| 0.03 | 5.4 % worse | 16.2 % better | 6.2 % better | 0.3 % better |
| 0.1 | 6.8 % worse | 16.4 % better | 6.0 % better | 0.6 % worse |
| 0.3 | 7.3 % worse | 15.9 % better | 6.1 % better | 0.9 % worse |

- **λ = 0.01 is the best trade-off.** It gives most of the gain for the smallest cost. A higher λ
  costs more and gains almost nothing.
- **The gain is biggest when some people waited very long.** In `down_peak` at 8 calls per minute,
  the slowest passenger was 40 % faster, in 10 of 10 seeds.
- **It still beats Nearest:** 3.5 % lower average (102 of 160 runs) and a 20 % faster slowest
  passenger (139 of 160).
- **It does not prevent back-and-forth trips.** With λ = 0, 25 % of passengers ride away from their
  floor for part of the trip. With λ = 0.01 it is 27 %, because late passengers are served first
  even if others ride past their floor. Preventing this needs a direction rule, and that costs time:
  a classmate's simulator, which never moves against a rider, chose the same elevators for our 251
  requests but had an 11 % higher total time.

## On the ESP32

The same algorithm on the board, over Wi-Fi. Time the board needed to answer one call:

| Traffic | Average | Slowest 5 % | Max | Same as PC |
|---|---|---|---|---|
| `lunch` 10/min, 10 min, first version | 307 ms | 838 ms | 1502 ms | 3/3 runs |
| `lunch` 10/min, 10 min, fast search | **30 ms** | 56 ms | 85 ms | 3/3 runs |
| `up_peak` 16/min, 30 min, fast search | 84 ms | 142 ms | 173 ms | 1/1 run |
| `interfloor` 12/min, 30 min, fast search | 106 ms | 170 ms | 227 ms | 1/1 run |

The fast search made the board 10 times faster. Even in our heaviest traffic it answers in under a
quarter of a second, with no errors. Wi-Fi adds about 7-13 ms, with a few slow messages (up to 1 s
in one session). See [why_wifi.md](why_wifi.md).

## Conclusions

1. **Looking at what each elevator is doing matters most.** The two rules that ignore it are
   13-77 % worse. Closest car is the worst: it keeps sending people to the elevator near the lobby,
   even when it is busy.
2. **Counting everyone's time adds another 1-16 %** over Nearest. The gain comes from sharing stops:
   in the morning many people go from the lobby to a few floors, so joining an existing stop costs
   almost nothing. When there is little to share (`down_peak`, `interfloor`), the gain is small.
3. **When the building is overloaded, small differences disappear.** Two elevators handle about
   8-12 calls per minute here.
4. **Most passengers gain, but the slowest one needs extra protection.** A small penalty
   (λ = 0.01) makes the slowest passenger 14 % faster, for 3 % more average time.
5. **Predictions are accurate.** They are exact with fixed boarding times (tested). With random
   times (1158 stops, all four patterns at 12 calls per minute) the predicted door closing is off by
   0.29 s on average (2.1 s at most), and every elevator report corrects it.
6. **No elevator arrived full** in our runs, because the elevators plan with the same capacity rule.
7. **The ESP32 is fast enough** for this building, even in heavy traffic, and gives the same
   answers as the PC.

## Next steps

- Test more elevators and other buildings.
- Combine the penalty with a direction rule.
- Send idle elevators back to the lobby in the morning.
- Raise the contract gaps with the class (see the [low-level design](LLD.md)).
