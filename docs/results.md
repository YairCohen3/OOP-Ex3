# 6. Results and Conclusions

**Our algorithm (Insertion) beat every baseline on average in all 16 test conditions.** Against the
classic rules it won every one of 320 paired runs (13–77 % lower total time). Against the strongest
baseline, Nearest, it gained **13–16 % in morning rush** at normal loads and 3–6 % elsewhere.
On the ESP32 it makes the same decisions as on the PC, in under 0.25 s even in heavy traffic.

## The experiment

- 4 algorithms × 4 traffic patterns × 4 loads (4, 8, 12, 16 calls per minute) × 10 random seeds,
  30 minutes each: **640 simulations**.
- For each pattern, load and seed, all algorithms get **the same passengers**, and each passenger
  gets **the same random draw** for boarding and exit (every passenger has their own random stream,
  so the order of events does not change it).
- All algorithms use the same physics and the same stop ordering inside an elevator; they differ
  only in **which elevator** they choose.

| Algorithm | Chooses the elevator that… |
|---|---|
| **Insertion** (ours) | adds the least to everyone's total time |
| Nearest | picks the new passenger up first |
| Closest car (classic) | is the fewest floors away, ignoring its queue |
| Round-robin (classic) | is next in turn, ignoring its state |

Run it with `python -m experiments run`, then `analyze` and `plot`. Data:
[runs.csv](../results/experiments/runs.csv), all tables: [summary.md](../results/experiments/summary.md).

## Average total time

![Load curves](images/exp_load_curves.png)

**Against the classic rules:** Insertion won all 160 pairs against each. Its total time was lower by
13–60 % than Round-robin and 30–77 % than Closest car; the gap grows with the load.

**Against Nearest** (seeds won out of 10; **bold** = clear at 95 % confidence):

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
- **The single slowest passenger** is better on average in 12 conditions and worse in 4; never
  clearly worse, but minimizing the total does not protect the worst case.

## On the ESP32

Same algorithm on the board over Wi-Fi; time the board needed to answer one request:

| Traffic | Mean | Slowest 5 % | Max | Same as PC |
|---|---|---|---|---|
| `lunch` 10/min, 10 min – first version | 307 ms | 838 ms | 1502 ms | 3/3 runs |
| `lunch` 10/min, 10 min – fast search | **30 ms** | 56 ms | 85 ms | 3/3 runs |
| `up_peak` 16/min, 30 min – fast search | 84 ms | 142 ms | 173 ms | 1/1 run |
| `interfloor` 12/min, 30 min – fast search | 106 ms | 170 ms | 227 ms | 1/1 run |

The fast search (see the allocation method) made the board 10× faster; even in our heaviest traffic
it answers in under a quarter of a second, with no errors. The link adds ~7–13 ms typically, with
occasional slow messages (up to 1 s in one session) – see [why_wifi.md](why_wifi.md).

## Conclusions

1. **Thinking about the queue matters most.** The two rules that ignore the elevators' work
   (Closest car, Round-robin) are 13–77 % worse. Closest car is the worst: it keeps sending people
   to the elevator standing near the lobby even when it is busy.
2. **Counting everyone's time adds 3–16 % more** over Nearest. The gain comes from grouping: in
   morning rush many people go from the lobby to a few floors, so joining an existing stop costs
   almost nothing. With little to group (`down_peak`, `interfloor`) the gain is small.
3. **Overload hides small differences.** Two elevators handle about 8–12 calls per minute here.
4. **Most passengers gain**, but protecting the worst case needs an extra rule.
5. **Predictions:** exact with fixed boarding times (tested); with random ones the predicted door
   closing is off by 0.27 s on average (3.1 s at most), and each elevator report corrects it.
6. **No elevator arrived full** in our runs – by design: elevators plan with the same capacity rule.
7. **The ESP32 is fast enough** for this building even in heavy traffic, and gives the same answers
   as the PC.

## What we would do next

- Test more elevators and other buildings.
- Add a penalty for very long waits; send idle elevators back to the lobby in the morning.
- Raise the contract gaps with the class (see the low-level design).
