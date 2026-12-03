"""Static elevator data and the physics formulas shared by the algorithm and the simulator.

MicroPython-compatible: no type annotations, no dataclasses, only the `math` module.
"""
import math


def expand_floors(floors):
    """Turn a contract `Floors` value (range object or array) into a set of ints."""
    if isinstance(floors, dict):
        return set(range(floors["min"], floors["max"] + 1))
    return set(floors)


class ElevatorSpec:
    """Immutable description of one elevator, built from a contract `Elevator` object."""

    def __init__(self, elevator_id, floors, initial_floor, capacity, max_weight_kg,
                 door_open, door_close, speed, accel, board_mean, board_std, board_min):
        self.id = elevator_id
        self.floors = floors
        self.initial_floor = initial_floor
        self.capacity = capacity
        self.max_weight_kg = max_weight_kg
        self.door_open = door_open
        self.door_close = door_close
        self.speed = speed
        self.accel = accel
        self.board_mean = board_mean
        self.board_std = board_std
        self.board_min = board_min

    @staticmethod
    def from_config(d):
        """Build from a contract `Elevator` dict. The only place that knows the contract's key names."""
        bt = d["boarding_time_s"]
        return ElevatorSpec(
            elevator_id=d["id"],
            floors=expand_floors(d["floors"]),
            initial_floor=d["initial_floor"],
            capacity=d["max_persons"],
            max_weight_kg=d["max_weight_kg"],
            door_open=d["door_open_s"],
            door_close=d["door_close_s"],
            speed=d["max_speed_floors_per_s"],
            accel=d["acceleration_floors_per_s2"],
            board_mean=bt["mean"],
            board_std=bt["std"],
            board_min=bt["min"],
        )

    def serves(self, src, dst):
        """True if the elevator stops at both floors."""
        return src in self.floors and dst in self.floors

    def travel_time(self, from_floor, to_floor):
        """Rest-to-rest travel time: accelerate, (cruise,) decelerate.

        Short trip (never reaches max speed): 2 * sqrt(distance / a)
        Long trip:                            distance / v + v / a
        """
        distance = abs(to_floor - from_floor)
        if distance == 0:
            return 0.0
        if distance < self.speed * self.speed / self.accel:
            return 2.0 * math.sqrt(distance / self.accel)
        return distance / self.speed + self.speed / self.accel

    def position(self, from_floor, to_floor, elapsed):
        """Position (in floors) `elapsed` seconds into a rest-to-rest trip. Used by the GUI."""
        distance = abs(to_floor - from_floor)
        total = self.travel_time(from_floor, to_floor)
        e = min(max(elapsed, 0.0), total)
        a, v = self.accel, self.speed
        if distance < v * v / a:                      # triangle: accelerate half, decelerate half
            covered = 0.5 * a * e * e if e <= total / 2 else distance - 0.5 * a * (total - e) ** 2
        else:                                         # trapezoid: accelerate, cruise, decelerate
            ta = v / a
            if e <= ta:
                covered = 0.5 * a * e * e
            elif e <= total - ta:
                covered = 0.5 * a * ta * ta + v * (e - ta)
            else:
                covered = distance - 0.5 * a * (total - e) ** 2
        direction = 1 if to_floor >= from_floor else -1
        return from_floor + direction * covered

    def dwell_time(self, n_passengers, boarding_total=None):
        """Time from stopping until ready to move: doors open + boarding/exiting + doors close.

        The algorithm passes only `n_passengers` (forecast with the mean boarding time).
        The simulator passes the sum of the actually drawn times as `boarding_total`.
        """
        if boarding_total is None:
            boarding_total = n_passengers * self.board_mean
        return self.door_open + boarding_total + self.door_close
