# 4. Allocation Method

**Rule:** give each new passenger the elevator where they add the least to the total time of
everyone: their own trip, plus the delay they cause to the people already planned.

## Steps

For each new passenger:

1. Take every elevator that serves both of their floors.
2. Try every place in the elevator's stop list for the pickup, and every later place for the
   drop-off. If there is already a stop on that floor, also try joining it.
3. Skip options where the car would be too full.
4. For each elevator, compute the added time of its best option (formula below).
5. Choose the elevator with the smallest added time. On a tie, choose the one listed first.
6. The answer is final.

The elevators order their stops with the same code, so the plan is the route they really take.

## Other rules we compare with

All of them use the same physics and stop order. Only the choice of elevator is different.

- **Nearest:** the elevator that picks up the new passenger first. It ignores everyone else.
- **Closest car** (classic): the elevator whose next stop is the fewest floors away.
- **Round-robin** (classic): the elevators take turns.

## Fair insertion: protecting the slowest passenger

Lowering the total can make one person wait a very long time, because an extra stop for them is
cheap if it saves time for several others. Fair insertion (`FairInsertionDispatcher`) adds a
penalty to the cost:

- Each passenger has a **due time**: their call time, plus twice their direct trip, plus 30 s.
- Arriving before the due time adds nothing. After it, every second costs more than the one before
  (squared), so being a little late barely counts and being very late is expensive.
- The weight λ sets how much the penalty matters compared to the total. λ = 0 is plain Insertion.

The elevators order their stops with the same cost, so the penalty changes the route too. We use
λ = 0.01, which gave the best trade-off in our experiment ([results](results.md)).

## Formulas

**Added time** of option $P$, for a passenger who calls at time $t$:

$$\Delta = \text{cost}(P) - \text{cost}(\text{current plan}), \qquad \text{cost} = \sum (\text{drop-off time} - t)$$

Call times never change, so only the drop-off times matter. Counting from $t$ keeps the numbers
small, which matters on the ESP32 (less precise numbers). Options less than 1 ms apart count as
equal: the first route found, or the elevator listed first, wins.

An elevator with $n$ planned stops has $\dfrac{(n+1)(n+2)}{2}$ options.

**Fast computation.** A new stop delays every later stop by the same amount (its *shift*). So we
compute the plan's times once, and each option takes only a few steps:

$$\Delta = \text{shift}_{\text{pickup}} \cdot N_{\ge p} + \text{shift}_{\text{drop-off}} \cdot N_{> d} + (D_{\text{new}} - t)$$

$N_{\ge p}$ is the number of people who get off after the pickup point, and $N_{> d}$ after the
drop-off point. The work grows with $n^2$ instead of $n^3$. In our tests this was 9-37 times
faster, with exactly the same choices (a test compares it with the slow way).

**Fair insertion.** Passenger $i$ called at $t_i$, is due at $u_i$, and is predicted to arrive at $D_i$:

$$u_i = t_i + 2\,\text{direct}_i + 30, \qquad \text{cost}_\lambda = \sum (D_i - t) + \lambda \sum \max(0,\ D_i - u_i)^2$$

$\Delta$ is computed in the same way, using $\text{cost}_\lambda$. Each option moves the planned
stops by known shifts, so we only check passengers who could become late: those whose due time is
less than the largest possible shift after their predicted arrival.

## Example

Example building: E1 starts at floor 0, E2 at floor 10, average boarding times.

**R1 at t = 0, floor 0 → 15.** Both elevators are empty.

| | Reaches floor 0 | Arrives at 15 | Δ |
|---|---|---|---|
| E1 | 2.00 | 29.12 | **29.12** |
| E2 | 13.13 | 33.63 | 33.63 |

E1 is chosen.

**R2 at t = 0.5, also 0 → 15.** In E1, R2 joins both of R1's stops. One more person getting in
(1.2 s) delays R1 by 1.2 s, and R2 arrives at 30.32. So Δ = 1.2 + 29.82 = **31.02**, against 33.13
in E2. E1 is chosen, and they share the elevator.

**Where Insertion and Nearest disagree.** E1 is leaving floor 10 with X (to 11) and A (to 20). E2 is
idle at floor 20. R5 goes from 11 to 12.

| | E1 (stops at 11 anyway) | E2 |
|---|---|---|
| Pickup time (Nearest chooses by this) | **5.65** | 12.30 |
| Δ (Insertion chooses by this) | 25.50 (the extra stop at 12 delays A) | **20.46** |

The tests check all the numbers in this example.

## Special cases

| Case | What happens |
|---|---|
| The car is full on the way | the pickup is planned after people get out. The end of the list always has room |
| The car is already on its way to a stop | that stop stays first |
| Someone joins while the doors are closing | the doors reopen |
| A new stop opens the doors on a rider's floor | the rider gets off there, and their later stop is removed |
| Someone cannot get in | they call again when the full car leaves. This does not happen in our simulator, because the elevators plan with the same capacity rule |
