from robot_io.drive import DriveGuard


def test_owner_expiry_and_stop():
    guard = DriveGuard()
    command = dict(action="turn_left", sent=1, owner="a", kwargs={"speed": 123})
    assert guard.accept(command, 1)
    assert not guard.accept(command, 1)
    assert not guard.accept(dict(command, sent=1.1, owner="b"), 1.1)
    assert guard.accept(dict(command, sent=1.2, action="stop_all"), 1.2)
    assert not guard.accept(dict(command, sent=1.15), 1.25)
    assert not guard.accept(dict(command, sent=1.3), 2)
    assert guard.accept(dict(command, sent=2, owner="b"), 2)


def test_invalid_arguments_never_take_control():
    guard = DriveGuard()
    for action, kwargs in [
        ("move_forward", {"speed": True}),
        ("turn_left", {"timeout": 1}),
        ("set_speed", {"motor_mask": 4}),
        ("set_both", {"motor_mask": 1, "direction_left": 4}),
        ("set_differential", {"speed_left": 50}),
        ("set_differential", {"speed_left": 0, "speed_right": 10, "direction_right": 0}),
    ]:
        assert not guard.accept(dict(action=action, kwargs=kwargs, owner="b", sent=1), 1)
        assert guard.owner is None
    speeds = dict(speed_left=10, speed_right=20)
    assert guard.accept(dict(action="set_differential", kwargs=speeds, owner="a", sent=1), 1)
