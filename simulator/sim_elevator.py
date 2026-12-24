"""The 'real' elevator in the simulation: a state machine driven by events."""
from algorithm.elevator_plan import ElevatorPlan

IDLE, MOVING, OPENING, BOARDING = "IDLE", "MOVING", "OPENING", "BOARDING"


class SimElevator:
    """Moves, opens doors, boards and drops passengers, and reports its state.

    Stop order: the elevator routes its own stops with the same insertion routine as the algorithm
    (`ElevatorPlan`), corrected at every stop with its real times. The dispatcher only chooses the
    elevator (contract §10); the elevator decides the order of its stops and reports it (§8).
    With `fairness` > 0 the elevator also weighs the lateness penalty when ordering its stops.
    """

    def __init__(self, spec, fairness=0.0):
        self.spec = spec
        self.plan = ElevatorPlan(spec, anchor_floor=spec.initial_floor, fairness=fairness)
        self.state = IDLE
        self.floor = spec.initial_floor
        self.inside = []          # Passengers on board
        self.boarded = set()      # request_ids already handled at the current stop
        self.closing_at = None    # when boarding ends and the doors start closing
        self.left_behind = []     # passengers who found the car full; they call again when it leaves
        self.token = 0            # invalidates a scheduled DOORS_CLOSED when boarding is extended

    # --- called by the simulator -----------------------------------------------------------

    def assign(self, passenger, sim):
        """Route a newly assigned passenger into this elevator's stops."""
        _, stops = self.plan.best_insertion(passenger.as_request())
        self.plan.commit(stops, sim.now)
        if self.state == IDLE:
            self._depart(sim)
        elif self._at_current_stop(passenger):
            self._late_boarding(passenger, sim)

    def handle(self, kind, sim):
        if kind == "ARRIVE":
            self.floor = self.plan.stops[0].floor
            self.state = OPENING
            sim.schedule(sim.now + self.spec.door_open, "DOORS_OPEN", self)
        elif kind == "DOORS_OPEN":
            self._doors_open(sim)
        elif kind == "DOORS_CLOSED":
            self._doors_closed(sim)

    def state_report(self, now):
        """ElevatorState in contract format."""
        return {"elevator_id": self.spec.id, "time_s": now, "floor": self.floor,
                "queue": self.plan.queue(), "persons": len(self.inside)}

    # --- state machine ---------------------------------------------------------------------

    def _depart(self, sim):
        """Leave for the next planned stop, or stay idle."""
        if not self.plan.stops:
            self.state = IDLE
            return
        target = self.plan.stops[0].floor
        self.state = MOVING
        sim.schedule(sim.now + self.spec.travel_time(self.floor, target), "ARRIVE", self)

    def _doors_open(self, sim):
        stop = self.plan.stops[0]
        self.state = BOARDING
        exiting = sorted((p for p in self.inside if p.request_id in stop.dropoffs),
                         key=lambda p: p.request_id)
        waiting = sorted((sim.passengers[r] for r in stop.pickups if r not in self.boarded),
                         key=lambda p: p.request_id)
        free = self.spec.capacity - (len(self.inside) - len(exiting))
        boarding, left_behind = waiting[:max(free, 0)], waiting[max(free, 0):]

        total = 0.0
        for p in exiting:
            total += sim.draw_boarding(self.spec, p, "out")
            self.inside.remove(p)
            p.dropoff_time = sim.now
            sim.log.record(p, "DROPOFF", sim.now, self.floor)
        for p in boarding:
            total += sim.draw_boarding(self.spec, p, "in")
            self._board(p, sim)
        for p in left_behind:
            self._forget(p.request_id)
            self.left_behind.append(p)

        self.closing_at = sim.now + total
        self._schedule_close(sim)

    def _doors_closed(self, sim):
        report = self.state_report(sim.now)
        report["queue"] = self.plan.queue()[1:]  # the stop just finished is no longer queued
        self.plan.apply_state(report)
        self.boarded = set()
        sim.report(report)
        self._depart(sim)
        for p in self.left_behind:   # they watched the full car leave, and call again now
            sim.retry(p)
        self.left_behind = []

    # --- helpers ---------------------------------------------------------------------------

    def _board(self, p, sim):
        self.inside.append(p)
        self.boarded.add(p.request_id)
        p.pickup_time = sim.now
        sim.log.record(p, "PICKUP", sim.now, self.floor)

    def _forget(self, rid):
        """Remove a passenger who could not board from every planned stop, including the current
        one (so a reopening of the doors does not try to board them again)."""
        current, rest = self.plan.stops[0], self.plan.stops[1:]
        if rid in current.pickups:
            current.pickups.remove(rid)
        for s in rest:
            for ids in (s.pickups, s.dropoffs):
                if rid in ids:
                    ids.remove(rid)
        self.plan.stops = [current] + [s for s in rest if s.n_moving() > 0]

    def _at_current_stop(self, passenger):
        stop = self.plan.stops[0]
        return (self.state == BOARDING and stop.floor == self.floor
                and passenger.request_id in stop.pickups)

    def _late_boarding(self, p, sim):
        """A passenger merged into the stop where the doors are open (or already closing)."""
        if sim.now <= self.closing_at:
            # Doors still open: board behind the others, if there is room.
            if len(self.inside) >= self.spec.capacity:
                self._forget(p.request_id)
                self.left_behind.append(p)
                return
            self.closing_at += sim.draw_boarding(self.spec, p, "in")
            self._board(p, sim)
            self._schedule_close(sim)
        else:
            # Doors closing: reopen, as a real elevator does.
            self.token += 1
            self.state = OPENING
            sim.schedule(sim.now + self.spec.door_open, "DOORS_OPEN", self)

    def _schedule_close(self, sim):
        self.token += 1
        sim.schedule(self.closing_at + self.spec.door_close, "DOORS_CLOSED", self, self.token)
