"""The original, straightforward insertion search, kept as a reference for tests.

It copies the plan for every option and recomputes the whole timeline and penalty (O(n^3) per
elevator).
ElevatorPlan.best_insertion must return the same answer, faster.
"""
from algorithm.elevator_plan import EPSILON
from algorithm.stop import Stop


def reference_best_insertion(plan, request):
    rid, now = request["request_id"], request["time_s"]
    src, dst = request["src"], request["dst"]
    if not plan.spec.serves(src, dst):
        return None
    due = plan.due_time(request)
    base = full_cost(plan, plan.stops, now)
    best = None
    for stops, p in pickup_options(plan, rid, src, now):
        for candidate in dropoff_options(stops, p, rid, dst, due):
            c = full_cost(plan, candidate, now)
            if c is None:
                continue
            delta = c - base
            if best is None or delta < best[0] - EPSILON:
                best = (delta, candidate)
    if best is None:
        return None
    return best[0], plan._get_off_early(best[1])      # the same last step as the fast search


def full_cost(plan, stops, now):
    """Total time, plus fairness x lateness penalty, computed from scratch."""
    c = plan.cost(stops, now)
    if c is None or plan.fairness <= 0:
        return c
    return c + plan.fairness * plan.penalty(stops, now)


def copy_stops(stops):
    return [s.copy() for s in stops]


def pickup_options(plan, rid, floor, now):
    n = len(plan.stops)
    for i in range(1 if n else 0, n + 1):
        stops = copy_stops(plan.stops)
        stops.insert(i, Stop(floor, pickups=[rid]))
        yield stops, i
    for k in range(n):
        if plan.stops[k].floor == floor:
            stops = copy_stops(plan.stops)
            stops[k].pickups.append(rid)
            if k == 0:
                first = plan.stops[0]
                closing = (plan.timeline(plan.stops[:1], now)[0]
                           + first.n_moving() * plan.spec.board_mean + first.extra_s)
                if now > closing:
                    stops[0].extra_s += (now - closing) + plan.spec.door_open
            yield stops, k


def dropoff_options(stops, p, rid, floor, due):
    for j in range(p + 1, len(stops) + 1):
        candidate = copy_stops(stops)
        candidate.insert(j, Stop(floor, dropoffs=[rid], due={rid: due}))
        yield candidate
    for k in range(p + 1, len(stops)):
        if stops[k].floor == floor:
            candidate = copy_stops(stops)
            candidate[k].dropoffs.append(rid)
            candidate[k].due[rid] = due
            yield candidate
