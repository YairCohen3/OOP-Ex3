# 1. The Problem

A building has several elevators. Each passenger enters their destination floor before getting in,
so we know where they start and where they are going. We must tell them right away which elevator
to take, and we cannot change that answer later.

**Goal:** get passengers to their floor as fast as possible, on average.

The assignment calls this the *overall waiting time*: from the call until reaching the destination.
In our documents this is the **total time**. We use *waiting* only for the time until the passenger
is picked up.

## What we know

- **The building:** its floors and elevators. For each elevator: which floors it serves, where it
  starts, how many people fit, its speed and acceleration, door times, and how long one person takes
  to get in or out (random, around a known average).
- **The passengers:** they arrive one by one. For each one we know when they called, from which
  floor and to which floor. We never know who will come next.

## What we decide

1. **Which elevator** takes each passenger. It must serve both of their floors.
2. **In what order** each elevator visits its stops.

## Rules

1. The elevator stops at the passenger's start floor and destination floor.
2. It picks them up before it drops them off.
3. It never carries more people than fit. The contract has no passenger weight, so a weight limit
   would need a scale in the elevator.
4. It moves only with closed doors, at its real speed.
5. An answer is final. A passenger who cannot get in calls again.

## Formulas

**Times of passenger i**

| Symbol | Meaning |
|---|---|
| $t_i$ | call time (`ASSIGN`) |
| $P_i$ | doors open at the start floor (`PICKUP`) |
| $D_i$ | doors open at the destination (`DROPOFF`) |
| $w_i = P_i - t_i$ | waiting time |
| $T_i = D_i - t_i$ | total time (the assignment's "waiting time") |

**Goal.** The number of passengers is fixed, so this is the same as the lowest average:

$$\min \sum_i T_i$$

**Model.** Elevator $e$ serves floors $F_e$ and holds $C_e$ people. Passenger $i$ calls at $t_i$
from floor $s_i$ to floor $d_i$.

| | |
|---|---|
| Decision 1 | $x_{i,e} = 1$ if elevator $e$ takes passenger $i$, else 0 |
| Decision 2 | $\pi_e$, the order of elevator $e$'s stops |
| One elevator each | $\sum_e x_{i,e} = 1$ |
| Serves both floors | $x_{i,e} = 1 \Rightarrow s_i \in F_e \wedge d_i \in F_e$ |
| Pickup before drop-off | $t_i \le P_i < D_i$ |
| Capacity | people inside $e$ at any time $\le C_e$ |
| Online | $x_{i,e}$ is chosen at $t_i$, using only earlier calls and elevator reports, and never changes |

**Travel time** over $\Delta$ floors, with top speed $v$ and acceleration $a$:

$$
\text{travel}(\Delta)=\begin{cases}2\sqrt{\Delta/a} & \Delta < v^2/a \text{ (top speed is not reached)}\\[2pt] \Delta/v + v/a & \text{otherwise}\end{cases}
$$

**Stop time** when $k$ people get in or out, person $j$ taking $\beta_j$ seconds:

$$\text{stop} = \text{door open} + \sum_{j=1}^{k}\beta_j + \text{door close}, \qquad \beta_j = \max(\text{normal}(\mu,\sigma),\ \text{min})$$

For E1, one extra stop costs at least $v/a + 2.0 + 2.5 \approx 7.2$ s, and it delays everyone
inside or waiting further along. This is why grouping people who go to the same floor saves time.

## Why a simple rule

- We decide without knowing the future, and a decision cannot be undone.
- Even if we knew the whole future, the problem is NP-hard (it is a Dial-a-Ride problem), so there
  is no known fast way to find the best answer.
- Getting in and out takes a random time.
- The decision must be made at once, on a small ESP32.

So we use a fast greedy rule: give each new passenger the elevator where they add the least to
everyone's total time ([allocation method](allocation-method.md)).
