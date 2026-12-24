"""One stop in an elevator's plan. MicroPython-compatible."""


class Stop:
    """A floor where the elevator stops, with the passengers who board and exit there."""

    def __init__(self, floor, pickups=None, dropoffs=None, extra_s=0.0, due=None):
        self.floor = floor
        self.pickups = list(pickups) if pickups else []    # request_ids boarding here
        self.dropoffs = list(dropoffs) if dropoffs else []  # request_ids exiting here
        self.extra_s = extra_s                              # extra dwell, e.g. doors reopening
        self.due = dict(due) if due else {}                 # request_id -> time it "should" arrive

    def n_moving(self):
        """Passengers who board or exit here (determines the dwell time)."""
        return len(self.pickups) + len(self.dropoffs)

    def load_change(self):
        """Change in the number of passengers on board after this stop."""
        return len(self.pickups) - len(self.dropoffs)

    def copy(self):
        """Independent copy, so candidate plans can be modified without touching the real plan."""
        return Stop(self.floor, self.pickups, self.dropoffs, self.extra_s, self.due)

    def __repr__(self):
        return "Stop(%d, pickups=%s, dropoffs=%s)" % (self.floor, self.pickups, self.dropoffs)
