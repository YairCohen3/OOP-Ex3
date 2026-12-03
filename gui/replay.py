"""Replay model: the state of the building at any moment, rebuilt from output.csv + config.

No drawing here, so it can be tested without a display. `output.csv` only has the moments when doors
open; positions in between are recomputed with the same motion formula as the simulator.
"""
from algorithm.elevator_spec import ElevatorSpec


class Replay:
    def __init__(self, config, rows):
        self.specs = {}
        for e in config["building"]["elevators"]:
            spec = ElevatorSpec.from_config(e)
            self.specs[spec.id] = spec
        self.order = list(self.specs)
        self.passengers = self._passengers(rows)
        self.segments = {eid: self._segments(eid, rows) for eid in self.order}
        self.duration = max([r["time_s"] for r in rows] + [0.0])

    # --- building the timeline ---------------------------------------------------------------

    @staticmethod
    def _passengers(rows):
        """One entry per passenger; a retried call (R42.2) is merged into the original (R42)."""
        people = {}
        for r in rows:
            p = people.setdefault(r["request_id"].split(".")[0],
                                  {"src": r["src"], "assign": r["time_s"], "pickup": None,
                                   "dropoff": None, "elevator_id": None})
            if r["event"] == "ASSIGN":
                p["assign"] = min(p["assign"], r["time_s"])
            elif r["event"] == "PICKUP":
                p["pickup"], p["elevator_id"] = r["time_s"], r["elevator_id"]
            else:
                p["dropoff"] = r["time_s"]
        return list(people.values())

    def _segments(self, eid, rows):
        """List of (start, end, from_floor, to_floor, doors_open) covering the whole run."""
        spec = self.specs[eid]
        stops = sorted({(r["time_s"], r["floor"]) for r in rows
                        if r["elevator_id"] == eid and r["event"] in ("PICKUP", "DROPOFF")})
        segs, t, floor = [], 0.0, spec.initial_floor
        for opened, f in stops:
            if segs and segs[-1][4] and f == floor:
                # Same floor again (late boarder or doors reopening): keep the doors open longer.
                segs[-1] = (segs[-1][0], opened + spec.board_mean, f, f, True)
                t = opened
                continue
            arrive = opened - spec.door_open
            depart = max(arrive - spec.travel_time(floor, f), t)
            if segs and segs[-1][4]:                          # previous stop: doors close before leaving
                start = segs[-1][0]
                segs[-1] = (start, max(start, depart - spec.door_close), floor, floor, True)
                segs.append((max(start, depart - spec.door_close), depart, floor, floor, False))
            else:
                segs.append((t, depart, floor, floor, False))  # standing, doors closed
            segs.append((depart, arrive, floor, f, False))     # moving
            segs.append((arrive, opened, f, f, False))         # doors opening
            segs.append((opened, opened + spec.board_mean, f, f, True))  # end fixed by the next stop
            t, floor = opened, f
        segs.append((t, float("inf"), floor, floor, False))
        return segs

    # --- queries -------------------------------------------------------------------------------

    def elevator_at(self, eid, t):
        """(position in floors, doors_open, passengers inside) at time t."""
        spec = self.specs[eid]
        for start, end, a, b, doors in self.segments[eid]:
            if start <= t < end:
                position = spec.position(a, b, t - start) if a != b else a
                break
        inside = sum(1 for p in self.passengers
                     if p["elevator_id"] == eid and p["pickup"] <= t < p["dropoff"])
        return position, doors, inside

    def waiting_at(self, t):
        """{floor: number of passengers who have called and not yet boarded}."""
        waiting = {}
        for p in self.passengers:
            if p["assign"] <= t and (p["pickup"] is None or t < p["pickup"]):
                waiting[p["src"]] = waiting.get(p["src"], 0) + 1
        return waiting

    def delivered_at(self, t):
        return sum(1 for p in self.passengers if p["dropoff"] is not None and p["dropoff"] <= t)
