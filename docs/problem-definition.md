# 1. The Problem

A building has several elevators. Each passenger types their destination floor before getting in,
so we know where they start and where they go. We must tell them right away which elevator to take,
and we cannot change that answer later.

**Goal:** get passengers to their floor as fast as possible, on average.

**A note on words:** the assignment calls this the *overall waiting time* – from the call until
reaching the destination. We call it the **total time**, and use *waiting* only for the part until
the passenger is picked up. So when we minimize total time, we minimize the assignment's waiting
time.

## What we know

- **The building:** its floors and elevators. For each elevator: which floors it stops at, where it
  starts, how many people fit, how fast it moves and speeds up, how long the doors take, and how
  long one person takes to get in or out (random, around a known average).
- **The passengers:** they arrive one at a time. For each one we know when they called, from which
  floor and to which floor. We never know who will come next.

## What we decide

1. **Which elevator** takes each passenger. It must stop at both of their floors.
2. **In what order** each elevator visits its stops.

## Rules

1. The elevator stops at the passenger's start and destination floors.
2. It picks them up before it drops them off.
3. It never carries more people than fit. (The contract has no passenger weight, so a weight limit
   needs the elevator's own scale.)
4. It moves only with closed doors, at its real speed.
5. An answer is final. A passenger who cannot get in calls again.

## Formulas

**Times of passenger $i$:**

| | |
|---|---|
| $t_i$ | call (`ASSIGN`) |
| $P_i$ | doors open at their start floor (`PICKUP`) |
| $D_i$ | doors open at their destination (`DROPOFF`) |
| waiting | $w_i = P_i - t_i$ |
| riding | $u_i = D_i - P_i$ |
| **total** (the assignment's "waiting time") | $T_i = D_i - t_i$ |

**Goal** (the number of passengers is fixed, so this is the same as the smallest average):

$$\min \sum_i T_i$$

**The model.** Elevators $e$ with floors $F_e$ and capacity $C_e$; passenger $i$ calls at $t_i$
from $s_i$ to $d_i$.

| | |
|---|---|
| Choice 1 | $x_{i,e} = 1$ if elevator $e$ takes passenger $i$, else 0 |
| Choice 2 | $\pi_e$: the order of $e$'s stops |
| One elevator each | $\sum_e x_{i,e} = 1$ |
| It stops at both floors | $x_{i,e} = 1 \Rightarrow s_i \in F_e \wedge d_i \in F_e$ |
| Pick up before drop off | $t_i \le P_i < D_i$ |
| Capacity | people inside $e$ at any moment $\le C_e$ |
| No looking ahead | $x_{i,\cdot}$ is chosen at $t_i$, knowing only earlier passengers and elevator reports, and never changes |

**Travel time** over $\Delta$ floors, from stop to stop, with top speed $v$ and acceleration $a$:

$$
\text{travel}(\Delta)=\begin{cases}2\sqrt{\Delta/a} & \text{if } \Delta < v^2/a \text{ (too short to reach top speed)}\\[2pt] \Delta/v + v/a & \text{otherwise}\end{cases}
$$

**Stop time** when $k$ people get in or out, person $j$ taking $\beta_j$:

$$\text{stop} = \text{doors open} + \sum_{j=1}^{k}\beta_j + \text{doors close}, \qquad \beta_j = \max(\text{normal}(\mu,\sigma),\ \text{min})$$

Example (E1): one extra stop costs at least $v/a + 2.0 + 2.5 \approx 7.2$ s, for **everyone** inside
or waiting further along. That is why putting people going to the same floor together saves time.

## Why we use a simple rule

- We decide **without knowing the future**, and cannot undo a choice.
- Even with the whole future known, this is a known hard problem (Dial-a-Ride, **NP-hard**): no one
  knows a fast way to find the best answer.
- Getting in and out takes a **random** time.
- The choice must be made **at once, on a small ESP32**.

So we use a fast rule: give each new passenger the elevator where they add the least to everyone's
total time ([allocation-method.md](allocation-method.md)).
