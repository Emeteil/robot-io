DRIVE = {
    "move_forward",
    "move_backward",
    "turn_left",
    "turn_right",
    "rotate_left",
    "rotate_right",
    "set_speed",
    "set_direction",
    "set_both",
    "set_differential",
}
STOP = {"stop_all", "brake"}


def valid_arguments(action, arguments):
    if not isinstance(arguments, dict) or any(type(value) is not int for value in arguments.values()):
        return False
    if not action.startswith("set_"):
        return arguments.keys() <= {"speed"} and 0 <= arguments.get("speed", 150) <= 255

    speeds = {"speed_left", "speed_right"}
    directions = {"direction_left", "direction_right"}
    if action == "set_differential":
        if not speeds <= arguments.keys() <= speeds | directions:
            return False
        valid_directions = (1, 2)
    else:
        if arguments.get("motor_mask") not in (1, 2, 3):
            return False
        allowed = {"set_speed": speeds, "set_direction": directions, "set_both": speeds | directions}
        if not arguments.keys() <= allowed[action] | {"motor_mask"}:
            return False
        valid_directions = (0, 1, 2, 3)
    return all(0 <= arguments[key] <= 255 for key in speeds & arguments.keys()) and all(
        arguments[key] in valid_directions for key in directions & arguments.keys()
    )


class DriveGuard:
    def __init__(self):
        self.owner = None
        self.until = 0
        self.last = 0

    def accept(self, command, now):
        action = command["action"]
        sent = command["sent"]
        if not self.last < sent <= now or now - sent > 0.3:
            return False
        if action in STOP:
            self.owner = None
        elif action in DRIVE:
            if self.owner and self.owner != command["owner"] and self.until > now:
                return False
            if not command.get("owner"):
                return False
            if not valid_arguments(action, command["kwargs"]):
                return False
            self.owner = command["owner"]
            self.until = sent + 0.35
        else:
            return False
        self.last = sent
        return True
