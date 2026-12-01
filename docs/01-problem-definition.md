# 1. The Optimization Problem

This document defines formally the problem of allocating an elevator to a destination-dispatch
request. All notation follows the shared class contract ([`contract/CONTRACT.he.md`](../contract/CONTRACT.he.md)).

## 1.1 Informal statement

A building has several elevators. Passengers arrive over time. Each passenger enters their
destination floor *before* boarding (destination dispatch), so at the moment of the call the system
knows both the source and the destination. The system must immediately and irrevocably tell the
passenger which elevator will serve them. The goal is to minimize the total time passengers spend
from the call until they arrive at their destination.

## 1.2 Inputs

**Building.** A set of floors $F \subset \mathbb{Z}$ (negative = basement, 0 = ground).

**Elevators.** A set $E$. Each elevator $e \in E$ has:

| Symbol | Contract key | Meaning |
|---|---|---|
| $F_e \subseteq F$ | `floors` | floors where $e$ can stop |
| $f_e^0 \in F_e$ | `initial_floor` | position at $t=0$, idle, doors closed |
| $C_e$ | `max_persons` | passenger capacity |
| $W_e$ | `max_weight_kg` | weight capacity |
| $v_e$ | `max_speed_floors_per_s` | maximum speed (floors/s) |
| $a_e$ | `acceleration_floors_per_s2` | acceleration = deceleration (floors/s²) |
| $\tau^{open}_e,\ \tau^{close}_e$ | `door_open_s`, `door_close_s` | door times |
| $\beta_e \sim \max(\mathcal{N}(\mu_e,\sigma_e^2),\ m_e)$ | `boarding_time_s` | boarding/exit time per passenger (random) |

**Requests.** A sequence $R = (r_1, r_2, \dots)$ revealed **online**, ordered by time. Each request is
$r_i = (t_i, s_i, d_i)$: at time $t_i$ one passenger at floor $s_i$ asks to go to floor $d_i \neq s_i$.
At time $t_i$ nothing is known about $r_{i+1}, r_{i+2}, \dots$

## 1.3 Decision variables

1. **Assignment.** When $r_i$ arrives, choose $x_i \in E_i$ where
   $E_i = \{ e \in E : s_i \in F_e \wedge d_i \in F_e \}$ is the set of *eligible* elevators.
   The choice is made at time $t_i$ and is **final** (contract §10).
2. **Routing.** For every elevator, the order of its stops (its `queue`). Adding $r_i$ to elevator $x_i$
   means inserting a pickup stop at $s_i$ and a drop-off stop at $d_i$ into its queue, or merging them
   into stops that already exist at those floors.

## 1.4 Derived quantities

For passenger $i$ (contract §12):

- $P_i$ – the time the doors are fully open at $s_i$ when the passenger boards (`PICKUP`)
- $D_i$ – the time the doors are fully open at $d_i$ (`DROPOFF`)
- Waiting time $w_i = P_i - t_i$
- Travel time $u_i = D_i - P_i$
- **Total time $T_i = D_i - t_i = w_i + u_i$**

**Travel time between stops.** Under the contract's motion model (constant acceleration up to
$v_e$, cruise, symmetric deceleration), a trip of $\Delta$ floors from rest to rest takes

$$
\text{travel}_e(\Delta) =
\begin{cases}
2\sqrt{\Delta / a_e}, & \Delta < v_e^2 / a_e \quad \text{(never reaches max speed)}\\[4pt]
\dfrac{\Delta}{v_e} + \dfrac{v_e}{a_e}, & \Delta \ge v_e^2 / a_e
\end{cases}
$$

**Time spent at a stop** where $k_{out}$ passengers exit and $k_{in}$ board:

$$
\text{dwell} = \tau^{open}_e + \sum_{j=1}^{k_{out}+k_{in}} \beta_{e,j} + \tau^{close}_e
$$

Every stop costs at least $\tau^{open}+\tau^{close}$ plus the boarding times, so it delays
**every passenger already in the car and every passenger still waiting further down the queue**.
That is why grouping passengers with the same destination saves time.

## 1.5 Constraints

1. **Eligibility:** $x_i \in E_i$ (the elevator stops at both $s_i$ and $d_i$).
2. **Precedence:** each passenger is picked up before being dropped off: $t_i \le P_i < D_i$.
3. **Capacity:** at every moment, the number of passengers in $e$ is at most $C_e$.
   (Passenger weights are not part of the contract, so the weight limit $W_e$ can only be enforced
   using `load_kg` reported in `ElevatorState`.)
4. **Kinematics and doors:** movement between stops follows $\text{travel}_e$, the car moves only with the doors
   closed, and it stops only at floors in $F_e$.
5. **Non-preemption:** an assignment cannot be changed later. If the assigned car arrives full, the
   passenger issues a *new* request with a new id (contract §9).

## 1.6 Objective

$$
\min \; \sum_{i} T_i \;=\; \sum_i \left( D_i - t_i \right)
$$

This is equivalent to minimizing the **average total time** $\bar T = \frac{1}{|R|}\sum_i T_i$, the
metric we report from `output.csv`. Secondary metrics that we also report but do not optimize
directly: average and maximum waiting time, maximum total time (fairness), and the 95th percentile.

## 1.7 Nature and difficulty of the problem

- **Online.** Decisions are made without knowledge of future requests, so no algorithm can
  guarantee the offline optimum. Algorithms are compared empirically on the same request files
  and seeds.
- **NP-hard even offline.** If the full list of requests were known in advance, the problem would
  generalize the *Dial-a-Ride Problem* (pickup-and-delivery with capacities and time windows),
  which is NP-hard. An exact solution is not practical in real time, and certainly not on an ESP32.
- **Stochastic.** Boarding times are random, so the algorithm works with expected values
  ($\mu_e$) and corrects its model using `ElevatorState` reports.
- **Real time on limited hardware.** Each decision must take a few milliseconds and fit in the
  ESP32's memory, so the method must be a fast heuristic.

**Consequence for the design:** the allocation method will be a greedy online heuristic. For every
new request, it estimates for each eligible elevator how much the total time of *all* passengers
would increase if the request were added to it (including the delay caused to passengers already
assigned), and picks the elevator with the smallest increase. Details are in the allocation method
document (task 5).
