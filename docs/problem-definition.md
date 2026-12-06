# 1. The Optimization Problem

## Setting

A building has several elevators and uses **destination dispatch**: a passenger enters the
destination floor before boarding, so the system knows both floors at call time. The system must
answer immediately with an elevator, and the answer is final. We want passengers to reach their
destination as fast as possible.

## Inputs

**Floors** $F$ (negative = basement, 0 = ground) and **elevators** $E$. For each elevator $e$
(contract key in brackets):

| | |
|---|---|
| $F_e \subseteq F$ | floors it stops at (`floors`) |
| $f^0_e$ | position at $t=0$, idle, doors closed (`initial_floor`) |
| $C_e$, $W_e$ | max passengers (`max_persons`), max load (`max_weight_kg`) |
| $v_e$, $a_e$ | max speed, acceleration = deceleration, in floors/s and floors/s² |
| $\tau^{open}_e$, $\tau^{close}_e$ | door times (`door_open_s`, `door_close_s`) |
| $\beta_e \sim \max(\mathcal N(\mu_e,\sigma_e^2), m_e)$ | boarding/exit time per passenger (`boarding_time_s`) |

**Requests** arrive **online**: $r_i = (t_i, s_i, d_i)$, one passenger at time $t_i$ from floor
$s_i$ to $d_i \neq s_i$. At $t_i$ nothing is known about later requests.

## Decisions

1. **Assignment:** at $t_i$ choose $x_i \in E_i = \{e : s_i \in F_e \wedge d_i \in F_e\}$. Final.
2. **Routing:** the order of each elevator's stops. A new passenger adds a pickup at $s_i$ and a
   drop-off at $d_i$, or joins existing stops on those floors.

## Times

For passenger $i$: $P_i$ = doors fully open at $s_i$ (`PICKUP`), $D_i$ = doors fully open at
$d_i$ (`DROPOFF`).

- waiting $w_i = P_i - t_i$, travel $u_i = D_i - P_i$, **total $T_i = D_i - t_i$**

**Travel** of $\Delta$ floors, rest to rest (accelerate, cruise, decelerate):

$$
\text{travel}(\Delta)=\begin{cases}2\sqrt{\Delta/a} & \Delta < v^2/a \\ \Delta/v + v/a & \text{otherwise}\end{cases}
$$

**Stop** with $k$ passengers moving in or out: $\tau^{open} + \sum_{j=1}^{k}\beta_j + \tau^{close}$.

Every stop delays everyone already inside and everyone still waiting further along the route.
For E1 an extra stop on a long trip costs at least $v/a + \tau^{open} + \tau^{close} \approx 7.2$ s,
which is why grouping passengers with the same destination pays off.

## Constraints

1. **Eligibility:** $x_i \in E_i$.
2. **Precedence:** $t_i \le P_i < D_i$.
3. **Capacity:** at most $C_e$ passengers on board. The contract has no passenger weight, so
   $W_e$ can only be enforced from the `load_kg` sensor.
4. **Physics:** the motion model above; moving only with doors closed; stops only on $F_e$.
5. **No reassignment:** a passenger who cannot board calls again with a new id (contract §9).

## Objective

$$\min \sum_i T_i = \sum_i (D_i - t_i)$$

Equivalent to minimizing the mean total time, since the number of requests is fixed. We also
report waiting time, p95 and maximum total time (fairness), but do not optimize them.

## Why a heuristic

- **Online:** decisions are made without future requests and cannot be undone, so no online
  algorithm can guarantee the optimum.
- **Hard even offline:** with all requests known in advance the problem generalizes the
  Dial-a-Ride problem, which is NP-hard.
- **Stochastic:** boarding times are random; we plan with the mean and correct from
  `ElevatorState` reports.
- **Real time on an ESP32:** every decision must be fast and small.

So we use a greedy heuristic: for each new request, choose the elevator where adding it increases
the total time of all passengers the least (see [04-allocation-method.md](04-allocation-method.md)).
