# 4. Allocation Method

**Greedy marginal-cost insertion.** For every new request, evaluate every feasible way to insert it
into every eligible elevator's current plan, and choose the one that increases the total time of
*all* passengers the least. Existing plans are never reordered; decisions are final.

## 4.1 Algorithm

On request $r = (t, s, d)$:

```
best ← none, best_cost ← ∞
for each elevator e, in config order:
    if s ∉ F_e or d ∉ F_e: continue                      # eligibility
    base ← cost(plan_e)
    for each pickup slot i, for each drop-off slot j ≥ i:  # precedence
        P ← plan_e with pickup at s in slot i, drop-off at d in slot j
            (merged into an existing stop at the same floor when possible)
        if timeline(P) exceeds capacity: continue           # capacity
        Δ ← cost(P) − base − t
        if Δ < best_cost − EPSILON: best ← (e, P), best_cost ← Δ
commit P to e;  return Response(r, e)
```

- `cost(P)` – sum of the predicted drop-off times *D* of all passengers in the plan.
- **Δ = the new passenger's total time + the delay caused to every passenger already planned.**
  Subtracting *t* does not change the choice; it makes Δ a meaningful number of seconds.
- Predictions use the mean boarding time and start from the plan's *anchor* (see LLD 3.3).
- With *n* planned stops there are (n+1)(n+2)/2 slot pairs, each evaluated in O(n).
- Ties (within `EPSILON = 0.001 s`) go to the elevator listed first in `config`.

**Who orders the stops.** The dispatcher only chooses the elevator (contract §10). The elevator
orders its own stops with the same insertion routine (LLD 3.2), so the dispatcher's forecasts match
what the elevator actually does.

**Baseline – `NearestDispatcher`:** the eligible elevator that picks the new passenger up first
(under the same routing). It ignores the delay it causes to everyone else. The two algorithms
therefore differ only in *what they minimize*.

## 4.2 Worked example

Building: `contract/example.config.json`. E1 at floor 0, E2 at floor 10; both serve 0 and 15.
Boarding time = mean.

**R1 – t = 0, 0 → 15.** Both elevators are empty, so Δ = R1's total time.

| | Travel to 0 | Doors open at 0 | Doors open at 15 | Δ |
|---|---|---|---|---|
| E1 | 0 | 2.00 | 29.12 | **29.12** |
| E2 | 11.33 | 13.13 | 33.63 | 33.63 |

→ **E1**, plan `[0: pick R1] [15: drop R1]`.

**R2 – t = 0.5, 0 → 15.**

- E1, merged into both existing stops: one more boarding (1.2 s) at floor 0 delays R1 by 1.2 s;
  R2 arrives at 30.32 → Δ = 1.2 + (30.32 − 0.5) = **31.02**.
- E2, empty: Δ = 33.63 − 0.5 = 33.13.

→ **E1**: both passengers share the car (total 30.32 + 29.82 = 60.14 s). Here the baseline agrees:
merging into E1 also gives R2 the earliest pickup (2.00 vs. 13.13).

**Where the two algorithms differ.** E1 is leaving floor 10 with rider X (to 11) and rider A (to 20);
E2 is idle at floor 20. R5 at t = 0 goes 11 → 12.

| | E1 (stops at 11 anyway) | E2 (idle at 20) | Choice |
|---|---|---|---|
| Pickup time (Nearest) | **5.65** | 12.30 | E1 |
| Δ (Insertion) | 25.50 – R5's trip + an extra stop at 12 that delays A | **20.46** | E2 |

Nearest grabs the faster pickup; Insertion sees that the extra stop costs rider A more than R5 gains.

## 4.3 Edge cases

| Case | Handling |
|---|---|
| All options exceed capacity now | Appending at the end of the queue is always feasible (the car is empty there) |
| Request merged into the stop where the doors are already closing | The doors reopen, as in a real elevator; the plan adds the reopening time to that stop (`extra_s`), so the forecast stays exact |
| Passenger cannot board (model was wrong) | New request with id `R42.2` (LLD 3.4) |
| Elevator heading to a stop | That stop is locked; insertions go after it (LLD 3.3) |
