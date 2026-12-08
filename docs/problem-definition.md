# 1. The Problem

A building has several elevators. A passenger types the destination floor before boarding
(destination dispatch), so we know where they start and where they go. We must answer right away
with an elevator, and we cannot change the answer later.

**Goal:** passengers should reach their destination as fast as possible, on average.

## What we know

- **The building:** its floors and its elevators. For each elevator: the floors it stops at,
  where it starts, how many people fit, its speed and acceleration, door times, and how long one
  person takes to get in or out (random, around a known mean).
- **The requests:** they arrive one by one, over time. Each one is one passenger: when, from which
  floor, to which floor. We never know the next request in advance.

## What we decide

1. **Which elevator** serves each request. It must stop at both floors.
2. **In which order** each elevator visits its stops.

## Rules

1. The elevator must stop at the passenger's source and destination.
2. Pick up before drop off.
3. Never more passengers than the elevator holds. (The contract has no passenger weight, so the
   weight limit can only come from the elevator's load sensor.)
4. The elevator moves by its physics and only with closed doors.
5. An answer is final. A passenger who cannot board calls again.

## Formulas

**Times of passenger $i$:**

| | |
|---|---|
| $t_i$ | call time (`ASSIGN`) |
| $P_i$ | doors fully open at the source (`PICKUP`) |
| $D_i$ | doors fully open at the destination (`DROPOFF`) |
| waiting | $w_i = P_i - t_i$ |
| travel | $u_i = D_i - P_i$ |
| **total** | $T_i = D_i - t_i$ |

**Objective** (the same as minimizing the average, since the number of passengers is fixed):

$$\min \sum_i T_i$$

**Formal model.** Elevators $e \in E$ with floors $F_e$ and capacity $C_e$; requests
$r_i = (t_i, s_i, d_i)$.

| | |
|---|---|
| Decision 1 | $x_{i,e} \in \{0,1\}$: request $i$ is served by elevator $e$ |
| Decision 2 | $\pi_e$: the order of $e$'s stops (each stop = a floor + who gets in and out) |
| One elevator each | $\sum_e x_{i,e} = 1$ |
| Eligible elevator | $x_{i,e} = 1 \Rightarrow s_i \in F_e \wedge d_i \in F_e$ |
| Pickup before drop-off | $t_i \le P_i < D_i$ |
| Capacity | passengers on board of $e$ at any moment $\le C_e$ |
| Online | $x_{i,\cdot}$ is fixed at $t_i$, using only $r_1 \dots r_i$ and the elevator reports received before $t_i$; it never changes |

$P_i$ and $D_i$ follow from $x$, $\pi$ and the physics below.

**Travel time** over $\Delta$ floors, from rest to rest, with top speed $v$ and acceleration $a$:

$$
\text{travel}(\Delta)=\begin{cases}2\sqrt{\Delta/a} & \text{if } \Delta < v^2/a \text{ (never reaches top speed)}\\[2pt] \Delta/v + v/a & \text{otherwise}\end{cases}
$$

**Stop time** with $k$ people getting in or out, each taking $\beta_j$:

$$\text{stop} = \text{door open} + \sum_{j=1}^{k}\beta_j + \text{door close}, \qquad \beta_j = \max(\text{normal}(\mu,\sigma),\ \text{min})$$

Example (E1): an extra stop on a long trip costs at least $v/a + 2.0 + 2.5 \approx 7.2$ s, for
**everyone** inside or waiting further along. That is why putting people with the same destination
together saves time.

## Why we use a heuristic

- We decide **without knowing the future**, and cannot undo a decision.
- Even knowing every request in advance, the problem is a version of Dial-a-Ride, which is
  **NP-hard**: no known method finds the best answer quickly.
- Boarding times are **random**.
- The decision must run **in real time on a small ESP32**.

So we use a fast greedy rule: give each new passenger to the elevator where they add the least to
everyone's total time ([allocation-method.md](allocation-method.md)).
