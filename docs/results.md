# 6. Results and Conclusions

**Our algorithm beat every other rule on average, in all 16 test conditions.** Against the two
simple rules it won all 320 paired runs (13–77 % less total time). Against the strongest one,
Nearest, it saved **13–16 % in the morning rush** at normal traffic, and 2–9 % elsewhere. A small
fairness penalty makes the slowest passenger **14 % faster** for 3 % more average time. On the
ESP32 it makes the same choices as on the PC, in under 0.25 s even in heavy traffic.

## The experiment

- 4 algorithms × 4 traffic patterns × 4 traffic levels (4, 8, 12, 16 calls per minute) × 10 random
  seeds, 30 minutes each: **640 simulations**.
- For each pattern, level and seed, all algorithms get **the same passengers**, and each person
  takes **the same time** to get in and out.
- All algorithms use the same physics and the same stop order; only **the chosen elevator** differs.

| Algorithm | Picks the elevator that… |
|---|---|
| **Insertion** (ours) | adds the least to everyone's total time |
| Nearest | picks the new passenger up first |
| Closest car (classic) | is the fewest floors away, whatever it is doing |
| Round-robin (classic) | is next in turn |

Run: `python -m analysis.experiments run`, then `analyze` and `plot`. Data:
[runs.csv](../results/experiments/runs.csv); all tables: [summary.md](../results/experiments/summary.md).

## Average total time

![Load curves](images/exp_load_curves.png)

**Against the simple rules:** ours won all 160 pairs against each. Total time was lower by 13–60 %
than Round-robin and 30–77 % than Closest car; the gap grows with traffic.

**Against Nearest** (in brackets: seeds won out of 10; **bold** = a clear win, 95 % confidence):

| Pattern | 4 /min | 8 /min | 12 /min | 16 /min |
|---|---|---|---|---|
| `up_peak` | **12.8 %** (9) | **15.8 %** (10) | **15.0 %** (10) | 4.0 % (7) |
| `down_peak` | **3.5 %** (8) | 3.1 % (7) | **3.7 %** (8) | **4.7 %** (10) |
| `lunch` | **7.1 %** (10) | **9.0 %** (10) | **7.4 %** (9) | **5.2 %** (8) |
| `interfloor` | **2.8 %** (9) | **5.8 %** (10) | 3.0 % (6) | **2.4 %** (8) |

## Is it fair?

![Paired gains](images/exp_paired_gain.png)

Compared with Nearest:

- **The slowest 5 % of passengers** do better on average in all 16 conditions (up to 20 %), clearly
  in 11.
- **The single slowest passenger** does better in 12 conditions and worse in 4 (never clearly
  worse). Lowering the total does not protect the worst case.

## Protecting the slowest passenger

Lowering the total can hurt one person a lot. In one run a passenger going from floor 1 to 17
(about 23 s direct) rode for 221 s, because every extra stop on the way saved time for others.
So we added a penalty for arriving much later than "due" (see the allocation method), with weight
λ, and ran Insertion with λ = 0, 0.01, 0.03, 0.1 and 0.3 on the same 160 scenarios (800 runs,
`python -m analysis.experiments fairness`).

![Fairness trade-off](images/exp_fairness.png)

Change against λ = 0, paired by scenario:

| λ | Average total | Slowest passenger | Standard deviation | Slowest 5 % |
|---|---|---|---|---|
| 0.01 | 3.1 % worse | **14.4 % better** | 6.5 % better | 1.4 % better |
| 0.03 | 5.3 % worse | 16.4 % better | 6.3 % better | 0.2 % better |
| 0.1 | 6.8 % worse | 16.3 % better | 6.0 % better | 0.8 % worse |
| 0.3 | 7.3 % worse | 15.8 % better | 6.4 % better | 0.9 % worse |

- **λ = 0.01 is the best deal:** most of the gain for the smallest price. Higher λ costs more and
  gains almost nothing.
- **The gain is biggest where some people waited very long:** `down_peak` at 8/min, the slowest
  passenger 40 % faster, in 10 of 10 seeds.
- **It still beats Nearest** on the same scenarios: 3.7 % lower average (108 of 160), and a 19 %
  faster slowest passenger (136 of 160).
- **It does not stop back-and-forth trips.** With λ = 0, 25 % of passengers ride away from their
  floor for part of the trip; with λ = 0.01, 27 %. The penalty gets late passengers out first, even
  if others ride past their floor. Avoiding that needs a direction rule, which costs more time: a
  classmate's simulator, which never moves against a rider, gave the same elevator choices on our
  251 requests but an 11 % higher total time.
- All tables (per pattern and load, with 95 % confidence): [summary.md](../results/experiments/summary.md).

## On the ESP32

The same algorithm on the board, over Wi-Fi. Time the board needed to answer one call:

| Traffic | Average | Slowest 5 % | Max | Same as PC |
|---|---|---|---|---|
| `lunch` 10/min, 10 min – first version | 307 ms | 838 ms | 1502 ms | 3/3 runs |
| `lunch` 10/min, 10 min – fast search | **30 ms** | 56 ms | 85 ms | 3/3 runs |
| `up_peak` 16/min, 30 min – fast search | 84 ms | 142 ms | 173 ms | 1/1 run |
| `interfloor` 12/min, 30 min – fast search | 106 ms | 170 ms | 227 ms | 1/1 run |

The fast search made the board 10× faster. Even in our heaviest traffic it answers in under a
quarter of a second, with no errors. Wi-Fi adds about 7–13 ms, with a few slow messages (up to 1 s
in one session) – see [why_wifi.md](why_wifi.md).

## Conclusions

1. **Looking at what each elevator is doing matters most.** The two rules that ignore it are
   13–77 % worse. Closest car is the worst: it keeps sending people to the elevator near the lobby
   even when it is busy.
2. **Counting everyone's time adds another 2–16 %** over Nearest. The gain comes from sharing
   stops: in the morning many people go from the lobby to a few floors, so joining an existing stop
   costs almost nothing. With little to share (`down_peak`, `interfloor`) the gain is small.
3. **When the building is overloaded, small differences disappear.** Two elevators handle about
   8–12 calls per minute here.
4. **Most passengers gain**, but protecting the slowest one needs an extra rule. A small penalty
   (λ = 0.01) does it: the slowest passenger 14 % faster, the average 3 % slower.
5. **Predictions:** exact with fixed boarding times (tested); with random ones the predicted door
   closing is off by 0.27 s on average (3.1 s at most), and every elevator report fixes it.
6. **No elevator arrived full** in our runs, because the elevators plan with the same capacity rule.
7. **The ESP32 is fast enough** for this building even in heavy traffic, and gives the same answers
   as the PC.

## Next steps

- Test more elevators and other buildings.
- Combine the penalty with a direction rule; send idle elevators back to the lobby in the morning.
- Raise the contract gaps with the class (see the low-level design).
