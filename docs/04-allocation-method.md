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
- Predictions use the mean boarding time and start from the plan's *anchor* (see LLD 3.2).
- With *n* planned stops there are (n+1)(n+2)/2 slot pairs, each evaluated in O(n).
- Ties (within `EPSILON = 0.001 s`) go to the elevator listed first in `config`.

**Baseline – `NearestDispatcher`:** the eligible elevator that reaches *s* first when the request is
appended to the end of its queue. It ignores the delay to others and never merges stops.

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

→ **E1**: both passengers share the car.

| | R1 | R2 | Total | Elevators used |
|---|---|---|---|---|
| Insertion | 30.32 | 29.82 | **60.14** | 1 |
| Nearest | 29.12 | 33.13 | 62.25 | 2 |

`NearestDispatcher` sends R2 to E2 (pickup 13.13 vs. 56.24 for E1, where R2 would be appended after
the trip to 15). The insertion method saves time *and* keeps E2 free. In `up_peak` traffic this
grouping effect repeats for every group sharing a destination.

## 4.3 Edge cases

| Case | Handling |
|---|---|
| All options exceed capacity now | Appending at the end of the queue is always feasible (the car is empty there) |
| Request merged into the stop where the doors are already closing | The doors reopen, as in a real elevator; the next `ElevatorState` corrects the model |
| Passenger cannot board (model was wrong) | New request with id `R42.2` (LLD 3.3) |
| Elevator heading to a stop | That stop is locked; insertions go after it (LLD 3.2) |
