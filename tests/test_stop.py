from algorithm.stop import Stop


def test_empty_stop():
    s = Stop(5)
    assert s.pickups == [] and s.dropoffs == []
    assert s.n_moving() == 0 and s.load_change() == 0


def test_counts_example_from_lld():
    # Floor 8 in the LLD example: R1 and R2 both exit
    s = Stop(8, dropoffs=["R1", "R2"])
    assert s.n_moving() == 2
    assert s.load_change() == -2


def test_mixed_stop():
    s = Stop(3, pickups=["R5"], dropoffs=["R1", "R2"])
    assert s.n_moving() == 3
    assert s.load_change() == -1


def test_copy_is_independent():
    original = Stop(0, pickups=["R1"])
    clone = original.copy()
    clone.pickups.append("R2")
    assert original.pickups == ["R1"]  # the original plan must not change
    assert clone.pickups == ["R1", "R2"]


def test_constructor_does_not_share_caller_lists():
    ids = ["R1"]
    s = Stop(0, pickups=ids)
    ids.append("R9")
    assert s.pickups == ["R1"]
