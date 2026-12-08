# 4. Allocation Method

**Rule:** give each new passenger to the elevator where they add the least to the total time of
**all** passengers – their own trip plus the delay they cause to everyone already planned.

## Steps

For a new request:

1. Take every elevator that stops at both floors.
2. Try every place in its stop list for the pickup, and every later place for the drop-off. If a
   stop on the same floor already exists, also try joining it.
3. Skip options that would overfill the elevator.
4. Compute the added total time (formula below) of the best option of each elevator.
5. Choose the elevator with the smallest added time; on a tie, the one listed first.
6. The answer is final.

The elevators order their stops with the same routine, so the prediction is the real route.

**Baselines** (same physics and routing, only the choice differs):

- **Nearest** – the elevator that picks the new passenger up first; ignores the delay to others.
- **Closest car** (classic) – the elevator whose next stop is the fewest floors away.
- **Round-robin** (classic) – elevators take turns.

## Formulas

Added total time of an option $P$ for a request made at time $t$:

$$\Delta = \text{cost}(P) - \text{cost}(\text{current plan}), \qquad \text{cost} = \sum (\text{drop-off time} - t)$$

Call times never change, so the drop-off times alone decide the total. Measuring from $t$ keeps the
numbers small, which matters for the ESP32's less precise floats. Options closer than 1 ms are a
tie: the first one found (route) or the elevator listed first (choice) wins.

Options per elevator with $n$ planned stops: $\dfrac{(n+1)(n+2)}{2}$.

**Fast evaluation.** A new stop delays every later stop by the same amount, its *shift*. So the plan's
schedule is computed once, and each option costs a few operations:

$$\Delta = \text{shift}_{\text{pickup}} \cdot N_{\ge p} + \text{shift}_{\text{drop-off}} \cdot N_{> d} + (D_{\text{new}} - t)$$

where $N_{\ge p}$ is the number of passengers who get off after the pickup point, and $N_{> d}$ after
the drop-off point. That makes the search $O(n^2)$ per elevator instead of $O(n^3)$: 9–37× faster
in our tests (more with longer queues), with exactly the same decisions (tested against the plain
search).

## Example

Example building, E1 at floor 0, E2 at floor 10, average boarding time.

**R1 at t = 0, floor 0 → 15.** Both elevators are empty.

| | Reaches floor 0 | Arrives at 15 | Δ |
|---|---|---|---|
| E1 | 2.00 | 29.12 | **29.12** |
| E2 | 13.13 | 33.63 | 33.63 |

→ E1.

**R2 at t = 0.5, also 0 → 15.** In E1, R2 joins both stops. One more person boarding (1.2 s)
delays R1 by 1.2 s; R2 arrives at 30.32. Δ = 1.2 + 29.82 = **31.02**, versus 33.13 in E2.
→ E1: both share the elevator.

**Where the two rules disagree.** E1 is leaving floor 10 with X (to 11) and A (to 20). E2 is idle
at 20. R5 goes 11 → 12.

| | E1 (stops at 11 anyway) | E2 |
|---|---|---|
| Pickup time – Nearest picks | **5.65** | 12.30 |
| Δ – Insertion picks | 25.50 (the extra stop at 12 delays A) | **20.46** |

These numbers are checked by the tests.

## Special cases

| Case | What happens |
|---|---|
| Elevator full along the way | the pickup is planned after people get out; the end of the list always has room |
| Elevator already heading to a stop | that stop stays first |
| Doors closing when someone joins | they reopen |
| Someone cannot board | they call again when the full car leaves (cannot happen in our simulator: elevators plan with the same capacity rule) |
