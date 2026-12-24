# 4. Allocation Method

**Rule:** give each new passenger the elevator where they add the least to the total time of
**everyone** – their own trip plus the delay they cause to people already planned.

## Steps

For each new passenger:

1. Take every elevator that stops at both of their floors.
2. Try every place in its stop list for the pickup, and every later place for the drop-off. If
   there is already a stop on that floor, also try joining it.
3. Skip options where the car would be too full.
4. Compute the added time (formula below) of each elevator's best option.
5. Pick the elevator with the smallest added time; if equal, the one listed first.
6. The answer is final.

The elevators order their stops with the same code, so the plan is the route they really take.

**Other rules we compare with** (same physics and stop order; only the choice differs):

- **Nearest** – the elevator that picks the new passenger up first; ignores everyone else.
- **Closest car** (classic) – the elevator whose next stop is the fewest floors away.
- **Round-robin** (classic) – elevators take turns.

## Option: protecting the slowest passenger

Lowering the total can make one person wait very long: an extra stop for them is cheap if it saves
time for several others. **Fair insertion** (`FairInsertionDispatcher`) adds a penalty to the cost:

- Each passenger has a **due time**: when they call, plus twice their direct trip, plus 30 s.
- Arriving before it costs nothing extra. Every second after it costs more and more (squared), so
  a little late barely counts, and very late is very expensive.
- The weight λ decides how much this matters against the total. λ = 0 is plain Insertion.

The elevators order their stops with the same cost, so the penalty changes the route too. We use
λ = 0.01, the best trade-off in our experiment ([results.md](results.md)).

## Formulas

Added time of option $P$ for a passenger who calls at time $t$:

$$\Delta = \text{cost}(P) - \text{cost}(\text{current plan}), \qquad \text{cost} = \sum (\text{drop-off time} - t)$$

Call times never change, so only the drop-off times matter. Counting from $t$ keeps the numbers
small, which matters for the ESP32's less precise numbers. Options less than 1 ms apart are equal:
the first one found (route) or the elevator listed first (choice) wins.

Options per elevator with $n$ planned stops: $\dfrac{(n+1)(n+2)}{2}$.

**Fast way to compute it.** A new stop delays every later stop by the same amount (its *shift*).
So we compute the plan's times once, and each option takes a few steps:

$$\Delta = \text{shift}_{\text{pickup}} \cdot N_{\ge p} + \text{shift}_{\text{drop-off}} \cdot N_{> d} + (D_{\text{new}} - t)$$

$N_{\ge p}$ = people who get off after the pickup point, $N_{> d}$ = after the drop-off point.
The work grows with $n^2$ instead of $n^3$: 9–37× faster in our tests, with exactly the same choices
(a test compares it with the slow way).

**Fair insertion.** Passenger $i$ called at $t_i$ and is due at $u_i$; their predicted drop-off is $D_i$:

$$u_i = t_i + 2\,\text{direct}_i + 30, \qquad \text{cost}_\lambda = \sum (D_i - t) + \lambda \sum \max(0,\ D_i - u_i)^2$$

$\Delta$ is computed the same way, with $\text{cost}_\lambda$. Each option moves the planned stops by
known shifts, so only the passengers who could become late are checked: those due less than the
largest possible shift after their predicted drop-off.

## Example

Example building: E1 at floor 0, E2 at floor 10, average boarding time.

**R1 at t = 0, floor 0 → 15.** Both elevators are empty.

| | Reaches floor 0 | Arrives at 15 | Δ |
|---|---|---|---|
| E1 | 2.00 | 29.12 | **29.12** |
| E2 | 13.13 | 33.63 | 33.63 |

→ E1.

**R2 at t = 0.5, also 0 → 15.** In E1, R2 joins both of R1's stops. One more person getting in
(1.2 s) delays R1 by 1.2 s; R2 arrives at 30.32. Δ = 1.2 + 29.82 = **31.02**, against 33.13 in E2.
→ E1: they share the elevator.

**Where the two rules disagree.** E1 is leaving floor 10 with X (to 11) and A (to 20). E2 is idle
at 20. R5 goes 11 → 12.

| | E1 (stops at 11 anyway) | E2 |
|---|---|---|
| Pickup time – Nearest picks | **5.65** | 12.30 |
| Δ – ours picks | 25.50 (the extra stop at 12 delays A) | **20.46** |

The tests check these numbers.

## Special cases

| Case | What happens |
|---|---|
| Car full on the way | the pickup is planned after people get out; the end of the list always has room |
| Car already on its way to a stop | that stop stays first |
| Doors closing when someone joins | they reopen |
| Someone cannot get in | they call again when the full car leaves (does not happen in our simulator, since the elevators plan with the same capacity rule) |
