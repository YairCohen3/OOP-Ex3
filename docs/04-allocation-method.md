# 4. Allocation Method

**Greedy marginal-cost insertion:** put each new request into the elevator where it increases the
total time of *all* passengers the least. Existing plans are not reordered; assignments are final.

## Algorithm

On request $r = (t, s, d)$:

```
best ← none
for each elevator e, in config order:
    if e does not stop at both s and d: skip
    base ← cost(plan_e)
    for each pickup slot i, each drop-off slot j ≥ i:
        P ← plan_e + pickup at s (slot i) + drop-off at d (slot j),
            merged into existing stops on the same floor when possible
        if P exceeds capacity: skip
        Δ ← cost(P) − base − t
        if Δ < best − EPSILON: best ← (e, P, Δ)
commit P to e; answer e
```

- $\Delta$ = the new passenger's total time **+ the delay it causes to everyone already planned**.
- Forecasts use the mean boarding time and start from the plan's anchor (see LLD).
- With $n$ stops there are $(n+1)(n+2)/2$ slot pairs, each checked in $O(n)$.
- The elevator orders its own stops with the same routine, so the forecast is the real route.

**Baseline, `NearestDispatcher`:** the elevator that picks the new passenger up first. Same
routing and physics; it ignores the delay to others.

## Worked example

`contract/example.config.json`, E1 at floor 0, E2 at floor 10, boarding time = mean.

**R1: t = 0, 0 → 15.** Both cars are empty, so Δ = R1's total time.

| | Travel to 0 | Doors open at 0 | Doors open at 15 | Δ |
|---|---|---|---|---|
| E1 | 0 | 2.00 | 29.12 | **29.12** |
| E2 | 11.33 | 13.13 | 33.63 | 33.63 |

→ E1.

**R2: t = 0.5, 0 → 15.** In E1 it joins both existing stops: one more boarding (1.2 s) delays R1 by
1.2 s, and R2 arrives at 30.32, so Δ = 1.2 + 29.82 = **31.02**. E2 gives 33.13. → E1, both share
the car. Nearest picks E1 too here (pickup at 2.00).

**Where they differ.** E1 is leaving floor 10 with X (to 11) and A (to 20); E2 is idle at 20.
R5: t = 0, 11 → 12.

| | E1 (stops at 11 anyway) | E2 | Choice |
|---|---|---|---|
| Pickup time (Nearest) | **5.65** | 12.30 | E1 |
| Δ (Insertion) | 25.50 (extra stop at 12 delays A) | **20.46** | E2 |

All these numbers are asserted in the tests.

## Edge cases

| Case | Handling |
|---|---|
| No room at the current position | appending at the end of the queue is always feasible |
| Car already heading to a stop | that stop is locked; insertions go after it |
| Joining a stop whose doors are closing | doors reopen; the plan adds the reopening time (`extra_s`) |
| Passenger cannot board | new request `R42.2` (never happened in 320 experiment runs) |
| Two elevators within `EPSILON` | the earlier one in config |
