"""EV3 lesson operations, their inputs and their hardware effects."""

MAX_MARK = 16_777_215  # every code is exact in a lesson DATAF
ROBOT_CALLS = {}


def add(op, kind="action", *, family=None, **args):
    ROBOT_CALLS[op] = dict(kind=kind, args=args)
    if family:
        ROBOT_CALLS[op]["family"] = family


PORT = list("ABCD")
PAIR = ["B", "A", "C", "D"]
UNIT = ["seconds", "degrees", "rotations"]
TURN = ["clockwise", "counterclockwise"]
BRAKE = ["brake", "hold", "float"]
PORTS = PORT + ["".join(x for i, x in enumerate(PORT) if mask & 1 << i)
                for mask in range(1, 16) if bin(mask).count("1") > 1]
CMP = ["<", ">", "=", "<=", ">="]
DIST = ["cm", "inches", "mm"]
STATE = ["pressed", "released"]
COLORS = ["red", "black", "blue", "green", "yellow", "white", "brown", "none"]
REMOTE = ["red up", "red down", "blue up", "blue down", "beacon"]
BUTTONS = ["center", "left", "right", "up", "down"]
ANGLE = CMP + ["changed by"]
LIGHT = ["green", "red", "orange", "green_pulse", "red_pulse", "orange_pulse",
         "green_flash", "red_flash", "orange_flash", "off"]
IMAGES = ["smile", "heart", "tick", "cross", "arrow", "surprised"]
SOUNDS = ["chime", "click", "alert", "pop"]

# What robot.color() and robot.button() return for each name.
NUMBERS = {"color": ("none", "black", "blue", "green", "yellow", "red", "white", "brown"),
           "button": ("none", "left", "center", "right", "up", "down")}

# The numbers that robot.remote() returns while a button is held, alone or with a second one.
HELD = {"red up": (1, 5, 6, 10), "red down": (2, 7, 8, 10), "blue up": (3, 5, 7, 11),
        "blue down": (4, 6, 8, 11), "beacon": (9,)}

add("motor", ports=PORTS, direction=TURN, amount=1, unit=UNIT, family="motor")
add("motor_at", ports=PORTS, amount=1, unit=UNIT, speed=25, family="motor")
add("motor_to", port=PORT, angle=90, speed=25, family="motor")
add("motor_start", ports=PORTS, direction=TURN, family="motor")
add("motor_stop", ports=PORTS, family="motor")
add("motor_until", ports=PORTS, condition=True, speed=25, family="motor")
add("motor_speed", ports=PORTS, speed=25, family="motor")
add("motor_brake", ports=PORTS, mode=BRAKE, family="motor")
add("motor_start_at", ports=PORTS, speed=25, family="motor")
add("motor_power", ports=PORTS, power=25, family="motor")
add("reset_degrees", ports=PORTS, family="motor")
add("degrees", "value", port=PORT, family="motor")
add("speed", "value", port=PORT, family="motor")

add("move", direction=["forward", "backward"], amount=1, unit=UNIT, family="movement")
add("steer", turn=0, amount=1, unit=UNIT, family="movement")
add("start_steer", turn=0, family="movement")
add("stop_moving", family="movement")
add("move_speed", speed=25, family="movement")
add("wheels", left=PAIR, right=["C", "A", "B", "D"], front=["normal", "turned"], family="movement")
add("move_brake", mode=BRAKE, family="movement")
add("drive", turn=0, amount=1, unit=UNIT, speed=25, family="movement")
add("tank", amount=1, unit=UNIT, left=25, right=25, family="movement")
add("start_drive", turn=0, speed=25, family="movement")
add("start_tank", left=25, right=25, family="movement")
add("drive_until", condition=True, turn=0, speed=25, family="movement")

add("image_for", image=IMAGES, seconds=1)
add("image", image=IMAGES)
add("write", text="Hello", line=1)
add("draw", text="Hi", x=0, y=0, font=["normal", "small", "large", "bold"])
add("line", x1=0, y1=0, x2=177, y2=127)
add("pixel", x=89, y=64)
add("clear")
add("led", color=LIGHT)

add("sound", name=SOUNDS)
add("start_sound", name=SOUNDS)
add("beep", hz=523, seconds=0.15)
add("start_beep", hz=440)
add("stop_sounds")
add("volume", percent=20)
add("note", note=60, seconds=0.2)

add("start", "hat")
add("when_color", "hat", port=3, color=COLORS)
add("when_touch", "hat", port=1, state=STATE)
add("when_distance", "hat", port=4, test=CMP, value=15, unit=DIST)
add("when_angle", "hat", port=2, test=ANGLE, value=45)
add("when_button", "hat", button=BUTTONS, state=STATE)
add("when", "hat", condition=True)
add("receive", "hat", message="go")
add("broadcast", message="go")
add("broadcast_wait", message="go")
add("mark", code=1)
add("when_timer", "hat", seconds=1)

add("wait", seconds=0.1)
add("wait_until", condition=True)
add("repeat", "loop", count=3)
add("forever", "loop")
add("until", "loop", condition=True)
add("if", "loop", condition=True)
add("if_else", "branch", condition=True)
add("stop", scope=["this stack", "all stacks", "exit program"])
add("stop_others")

add("light_is", "bool", port=3, test=CMP, value=35, family="sensor")
add("reflection", "value", port=3, family="sensor")
add("calibrate", port=3, level=["minimum", "maximum", "reset"], family="sensor")
add("wait_color", port=3, color=COLORS, family="sensor")
add("color_is", "bool", port=3, color=COLORS, family="sensor")
add("color", "value", port=3, family="sensor")
add("ambient_is", "bool", port=3, test=CMP, value=40, family="sensor")
add("ambient", "value", port=3, family="sensor")
add("wait_touch", port=1, state=STATE, family="sensor")
add("pressed", "bool", port=1, state=STATE, family="sensor")
add("wait_distance", port=4, test=CMP, value=15, unit=DIST, family="sensor")
add("distance_is", "bool", port=4, test=CMP, value=15, unit=DIST, family="sensor")
add("distance", "value", port=4, unit=DIST, family="sensor")
add("wait_angle", port=2, test=ANGLE, value=45, family="sensor")
add("angle_is", "bool", port=2, test=ANGLE, value=45, family="sensor")
add("angle", "value", port=2, family="sensor")
add("reset_angle", port=2, family="sensor")
add("gyro_rate", "value", port=2, family="sensor")
add("temperature", "value", port=1, family="sensor")
add("rgb", "value", part=["red", "green", "blue"], port=3, family="sensor")
add("proximity", "value", port=4, family="sensor")
add("remote", "value", port=4, channel=1, family="sensor")
add("remote_is", "bool", button=REMOTE, state=STATE, port=4, channel=1, family="sensor")
add("beacon_heading", "value", port=4, channel=1, family="sensor")
add("beacon_distance", "value", port=4, channel=1, family="sensor")
add("wait_button", button=BUTTONS, state=STATE, family="sensor")
add("button_is", "bool", button=BUTTONS, state=STATE, family="sensor")
add("button", "value", family="sensor")
add("timer", "value", family="sensor")
add("reset_timer", family="sensor")

add("random", "value", low=1, high=10)
for op, sign in zip(("plus", "minus", "multiply", "divide", "less", "equal", "greater"),
                    ("+", "−", "×", "÷", "<", "=", ">")):
    add(op, "bool" if sign in "<=>" else "value", a=1, b=2)
add("and", "bool", a=True, b=True)
add("or", "bool", a=True, b=False)
add("not", "bool", a=True)
add("join", "value", a="Hi ", b="there")
add("length", "value", text="Hello")
add("mod", "value", a=5, b=2)
add("round", "value", value=1.5)
add("math", "value", function="abs floor ceil sqrt sin cos tan asin acos atan ln log exp pow10".split(), value=1)

add("variable", "value", name="@score")
add("set", name="@score", value=0)
add("change", name="@score", value=1)
add("items", "value", name="@scores")
add("append", value=1, name="@scores")
add("delete", index=1, name="@scores")
add("delete_all", name="@scores")
add("insert", value=1, index=1, name="@scores")
add("replace", index=1, name="@scores", value=5)
add("item", "value", index=1, name="@scores")
add("size", "value", name="@scores")

add("define", "hat", name="@greet", params="@value")
add("call", name="@greet", arguments="Hi")
add("args", "value", a=1, b=2)
add("result", "value", name="@greet", arguments="Hi")
add("return", value=0)

# Inputs that Python may leave out. The first menu entry or the default is used.
DEFAULTS = {("beep", "seconds"), ("note", "seconds"), ("write", "line"), ("call", "arguments"), ("result", "arguments"),
            ("motor_to", "speed"), ("wheels", "front")}
for op, spec in ROBOT_CALLS.items():
    if spec.get("family") == "sensor":
        # Python only allows them at the end of a call.
        for key in reversed(spec["args"]):
            if key not in ("port", "state", "unit", "channel"):
                break
            DEFAULTS.add((op, key))

# Operations produced by Python syntax and built-in functions.
PYTHON_OPERATIONS = {op: dict(kind=kind, args=args) for op, kind, args in (
    ("print", "action", dict(text="")),
    ("break", "action", {}),
    ("continue", "action", {}),
    ("leave", "action", {}),
    ("choose", "value", dict(condition=True, a=1, b=0)),
    ("power", "value", dict(a=2, b=3)),
    ("least", "value", dict(a=1, b=2)),
    ("most", "value", dict(a=1, b=2)),
    ("trunc", "value", dict(value=1.5)),
    ("decimals", "value", dict(value=1.5, spec="0.1f")),
    ("copies", "value", dict(text="-", times=20)),
    ("total", "value", dict(name="@scores")),
    ("lowest", "value", dict(name="@scores")),
    ("highest", "value", dict(name="@scores")),
    ("contains", "bool", dict(value=1, name="@scores")),
    ("find", "value", dict(value=1, name="@scores")),
    ("occurs", "value", dict(value=1, name="@scores")),
    ("sort", "action", dict(name="@scores", descending=False)),
    ("atan2", "value", dict(y=1, x=1)),                 # in degrees, as robot.math("atan", x)
    ("nothing", "value", {}),                           # None
    ("is_none", "bool", dict(value=1)),
    ("bits", "value", dict(operation="and or xor".split(), a=6, b=3)),
    ("gcd", "value", dict(a=12, b=18)),
    ("power_mod", "value", dict(a=2, b=10, n=7)),
    ("letter", "value", dict(index=1, text="Hello")),
    ("part", "value", dict(text="Hello", first=1, last=2)),
    ("to_number", "value", dict(text="12", kind="int float".split())),
    ("inside", "bool", dict(part="e", text="Hello")),
    # A pair (2, 3) in a set or as a key is one number, or one text with a mark between its two texts.
    ("pair", "value", dict(a=2, b=3)),
    ("pair_of", "value", dict(name="@scores")),
    ("unpair", "value", dict(part=1, pair=0)),
    ("members", "value", dict(name="@scores", pairs=False)),        # a set as text
    ("fail", "action", dict(text="")),
    # A table keeps its rows one after the other. Every row has as many items as the first.
    ("cell", "value", dict(row=1, column=1, name="@table")),
    ("columns", "value", dict(row=1, name="@table")),
    ("put", "action", dict(row=1, column=1, name="@table", value=5)),
    ("row", "action", dict(row=1, name="@table", to="@scores")),
    ("set_row", "action", dict(row=1, name="@table", source="@scores")),
    ("add_row", "action", dict(source="@scores", name="@table")),
    ("delete_row", "action", dict(row=1, name="@table")),
    ("pairs", "value", dict(name="@scores", values="@scores", pairs=False)),
    # A dictionary of lists: the keys, where the list of each key begins, and the items of all lists.
    ("groups", "value", dict(name="@scores", starts="@scores", values="@scores", pairs=False)),
    # Arrays are tables, or lists for vectors. The result goes to the last name.
    ("combine", "action", dict(operation="plus minus multiply divide".split(), a="@array", b="@array", to="@array")),
    ("spread", "action", dict(operation="plus minus multiply divide power from into".split(), a="@array", value=2,
                              to="@array")),
    ("copy_array", "action", dict(a="@array", to="@array")),
    ("matmul", "action", dict(a="@array", b="@array", to="@array")),
    ("dot", "value", dict(a="@array", b="@array")),
    ("transpose", "action", dict(a="@table", to="@table")),
    ("full", "action", dict(value=0, rows=2, columns=2, to="@table")),
    ("identity", "action", dict(size=2, to="@table")),
    ("solve", "action", dict(a="@table", b="@array", work="@table", to="@array")),
)}
STORED = ("@scores", "@table", "@array")        # inputs that name a list, a table or either
TABLE_STEPS = {op for op, spec in PYTHON_OPERATIONS.items() if spec["kind"] == "action"
               and any(v in ("@table", "@array") for v in spec["args"].values() if isinstance(v, str))}
ONLY_READ = {op: ("source",) if op in ("add_row", "set_row") else ("name",) if op == "row" else ("a", "b")
             for op in TABLE_STEPS}             # inputs that a step leaves as they are
OPERATIONS = {**ROBOT_CALLS, **PYTHON_OPERATIONS}


def wheel_setting(left, right, front="normal"):
    """Ports are named from the chosen front. Both shafts turn the same way for straight travel."""
    return left + right, -1 if front == "turned" else 1
