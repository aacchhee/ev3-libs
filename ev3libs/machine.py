"""A cooperative classroom runtime. Time, inputs and output effects belong to the device."""

import math
import operator
import random

from .reader import LIST_LIMIT
from .operations import HELD, MAX_MARK, NUMBERS, OPERATIONS, TABLE_STEPS, wheel_setting
from .language import event_initializers, every, parameters, validate
from .loops import CALCULATES, pace
from .wording import TEXT_LIMIT, ascii_text, number_text
from .words import pair, power_mod, to_number, unpair

BUTTONS, COLORS = NUMBERS["button"], NUMBERS["color"]
COMPARE = {"<": operator.lt, ">": operator.gt, "=": operator.eq,
           "<=": operator.le, ">=": operator.ge}
MATH = {"abs": abs, "floor": math.floor, "ceil": math.ceil, "sqrt": math.sqrt,
        "ln": math.log, "log": math.log10, "exp": math.exp, "pow10": lambda x: 10.0 ** x}
for key in ("sin", "cos", "tan"):
    MATH[key] = lambda x, k=key: getattr(math, k)(math.radians(x))
    MATH["a" + key] = lambda x, k=key: math.degrees(getattr(math, "a" + k)(x))
BINARY = {"plus": operator.add, "minus": operator.sub, "multiply": operator.mul,
          "divide": operator.truediv, "mod": operator.mod, "less": operator.lt,
          "equal": operator.eq, "greater": operator.gt}
TESTS = {"when_color": "color_is", "when_touch": "pressed", "when_distance": "distance_is",
         "when_angle": "angle_is", "when_button": "button_is", "wait_color": "color_is",
         "wait_touch": "pressed", "wait_distance": "distance_is", "wait_angle": "angle_is",
         "wait_button": "button_is"}
SENSORS = {"pressed", "color", "color_is", "reflection", "light_is", "ambient", "ambient_is",
           "distance", "distance_is", "angle", "angle_is", "gyro_rate", "temperature", "proximity", "remote", "remote_is",
           "beacon_heading", "beacon_distance"}
ROOM = 20                                # degrees Celsius where nobody sets a temperature
PRINT_WIDTH, PRINT_LINES = 22, 12        # the normal font on a screen of 178 x 128 dots
SOUNDS = {"chime": (660, .35), "click": (900, .06), "alert": (330, .45), "pop": (520, .12)}


def number(value, lo=-1e9, hi=1e9):
    if value is None:
        raise ValueError("None is not a number")
    if type(value) not in (float, int):
        raise ValueError("Use a number here, not " + ("text" if isinstance(value, str) else "a yes/no value"))
    if not lo <= value <= hi:
        raise ValueError(f"Choose a number from {lo} to {hi}")
    return value


def integer(value, lo, hi):
    x = number(value, lo, hi)
    if x != int(x):
        raise ValueError("Use a whole number")
    return int(x)


def text(value):
    """Spell a value like the EV3 screen."""
    if isinstance(value, str):
        return ascii_text(value)[:TEXT_LIMIT]
    return "None" if value is None else number_text(value)


def spelled(items):
    """A list or a table as text, written like in Python."""
    return ("[" + ", ".join(map(piece, items)) + "]")[:TEXT_LIMIT]


def parted(items, pairs):
    """The keys of a dictionary as Python knows them."""
    return list(map(unpair, items)) if pairs else items


def piece(x):
    if isinstance(x, tuple):
        return "(" + ", ".join(map(piece, x)) + ")"
    return spelled(x) if isinstance(x, list) else f"'{text(x)}'" if isinstance(x, str) else text(x)


def flat(items):
    """The items of a vector, or of all rows of a matrix."""
    return [x for row in items for x in (row if isinstance(row, list) else [row])]


def like(items, shape):
    """Put the items in rows as in another vector or matrix."""
    if not shape or not isinstance(shape[0], list):
        return items
    width = len(shape[0])
    return [items[i:i + width] for i in range(0, len(items), width)]


def outline(items):
    """The rows and columns of a matrix, or the length of a vector."""
    return (len(items), len(items[0])) if items and isinstance(items[0], list) else (len(items),)


def fitting(a, b):
    if a != b:
        raise ValueError("The sizes of the arrays do not fit")


def matmul(a, b):
    upright, across = len(outline(b)) == 1, len(outline(a)) == 1
    rows, right = [a] if across else a, [[x] for x in b] if upright else b
    fitting(len(rows[0]) if rows else 0, len(right))
    out = [[number(sum(map(operator.mul, row, column))) for column in zip(*right)] for row in rows]
    return flat(out) if upright or across else out


def solve(a, b):
    """The same steps as on the brick, see arrays.py."""
    size = outline(a)
    fitting(size[0], size[-1])
    fitting(size[0], len(b))
    vector = len(outline(b)) == 1
    work, out = [row[:] for row in a], [[x] if vector else x[:] for x in b]
    for c in range(len(work)):
        r = max(range(c, len(work)), key=lambda r: abs(work[r][c]))
        if work[r][c] == 0:
            raise ValueError("This matrix has no inverse")
        for m in (work, out):
            m[c], m[r] = m[r], m[c]
        for r, row in enumerate(work):
            factor = row[c] / work[c][c]
            if r != c and factor:
                for m in (work, out):
                    m[r] = [x - factor * y for x, y in zip(m[r], m[c])]
    out = [[number(x / work[r][r]) for x in row] for r, row in enumerate(out)]
    return flat(out) if vector else out


BITS = {"and": operator.and_, "or": operator.or_, "xor": operator.xor}
SPREAD = {"power": lambda x, y: power(x, y), "from": lambda x, y: y - x, "into": lambda x, y: y / x}


def power(a, b):
    try:
        out = a ** b
    except OverflowError:
        raise ValueError("Choose a smaller number") from None
    if isinstance(out, complex):
        raise ValueError("This power has no answer")
    return out


def travel_time(amount, unit, fastest):
    amount = number(amount, 0.001, 100000)
    if unit == "seconds":
        return amount
    if not fastest:
        raise ValueError("Choose a nonzero speed for a turn")
    return amount * (360 if unit == "rotations" else 1) / (fastest * 10)


def speeds(turn, speed):
    # Classroom steering, -100 (turn left in place) to +100 (turn right).
    t = number(turn, -100, 100)
    outer = number(speed, -100, 100)
    inner = outer * (1 - abs(t) / 50)
    return (inner, outer) if t < 0 else (outer, inner)


class Simulator:
    """Virtual shafts use 10 degrees/s per speed point. No physical connection."""

    def __init__(self, inputs=None):
        self.now, self.trace = 0.0, []
        self.inputs = inputs or {}
        self.position = dict.fromkeys("ABCD", 0.0)
        self.running = {}
        self.screen, self.light, self.audio = {}, "off", None
        self.brakes = dict.fromkeys("ABCD", "brake")
        self.stopped = {}
        self.sound_end = self.clear_at = None
        self.printed = 0

    def log(self, *event):
        if len(self.trace) < 500:
            self.trace.append([round(self.now, 3), *event])

    def read(self, kind, port=0):
        if kind == "degrees":
            return round(self.position[port])
        if kind == "speed":
            return self.running.get(port, (0,))[0]
        missing = -1 if kind.startswith("beacon_distance") else ROOM if kind == "temperature" else 0
        value = self.inputs.get(kind + str(port), missing)
        if isinstance(value, list):
            value = next((v for t, v in reversed(value) if t <= self.now), missing)
        return number(value)

    def motor(self, ports, speeds, duration, power=False):
        self.log("power" if power else "move", ports, list(speeds), duration)
        for p, v in zip(ports, speeds):
            if v:
                self.running[p] = (v, None if duration is None else self.now + duration)
                self.stopped.pop(p, None)
            else:
                self.stop(p)

    def stop(self, ports):
        for p in ports:
            self.running.pop(p, None)
            self.stopped[p] = self.brakes[p]
            self.log("stop", p, self.brakes[p])

    def sound(self, hz, length, volume):
        self.audio = hz
        self.sound_end = None if length is None else self.now + length
        self.log("tone", hz, length, volume)

    def display(self, op, args):
        if op == "led":
            self.light = args[0]
        elif op == "clear":
            self.screen.clear()
            self.clear_at, self.printed = None, 0
        elif op in ("image", "image_for"):
            self.screen, self.printed = {"image": args[0]}, 0
            self.clear_at = self.now + number(args[1], 0) if op == "image_for" else None
        elif op in ("line", "pixel"):
            x1, y1, x2, y2 = args if op == "line" else args * 2
            self.screen[f"{x1},{y1},{x2},{y2}"] = ["", "line"]
        else:
            value, x, y, font = args
            self.screen[f"{x},{y}"] = [text(value), font]
        self.log(op, *args)

    def print(self, value):
        """Write below the last printed line. The screen scrolls when it is full."""
        value = text(value)
        for i in range(0, max(len(value), 1), PRINT_WIDTH):
            if self.printed == PRINT_LINES:
                moved = {}
                for key, shown in self.screen.items():
                    x, y, *rest = key.split(",")
                    if not rest and int(y) >= 10:
                        moved[f"{x},{int(y) - 10}"] = shown
                self.screen, self.printed = moved, PRINT_LINES - 1
            self.screen[f"0,{self.printed * 10}"] = [value[i:i + PRINT_WIDTH], "normal"]
            self.printed += 1
        self.log("print", value)

    def advance(self, seconds):
        end = round(self.now + seconds, 8)
        for port, (speed, finish) in list(self.running.items()):
            self.position[port] += speed * 10 * (min(finish or end, end) - self.now)
        self.now = end
        for port, (_, finish) in list(self.running.items()):
            if finish is not None and self.now >= finish - 1e-8:
                self.stop(port)
        if self.sound_end is not None and end >= self.sound_end:
            self.audio = self.sound_end = None
        if self.clear_at is not None and end >= self.clear_at:
            self.display("clear", [])

    def finish(self):
        self.stop("".join(self.running))
        self.audio = None


EMPTY = {None: 0, "n": 0, "b": False, "t": "0"}     # what the brick stores before the first "set"


class Scope(dict):
    """The inputs of a running function, and what the brick keeps in each."""
    kinds = {}


def kept(value, kind):
    """The value as the brick stores it: 1 for yes beside numbers, and no or "0" for something without a value yet."""
    if value is None:
        return None
    if kind == "t":
        return value if isinstance(value, str) else "0"
    return value if isinstance(value, str) or kind is None else bool(value) if kind == "b" else (
        int(value) if isinstance(value, bool) else value)


def count(value):
    """A number in a calculation. Yes counts as 1, as in Python and on the brick."""
    return number(kept(value, "n"))


class Machine:
    def __init__(self, program, device, seed=None):
        self.program = validate(program)
        self.pace = pace(self.program)
        self.device, self.rng = device, random.Random(seed)
        self.variables, self.lists, self.zeros, self.levels = {}, {}, {}, {}
        self.motor_speed = dict.fromkeys("ABCD", 75)
        self.wheels, self.move_speed, self.volume = ("BC", 1), 50, 100
        self.timer = device.now
        self.tasks, self.edge, self.origins = {}, {}, {}
        self.active = {}    # stack -> its latest task
        self.seq, self.current = 0, 0
        self.operations = 0
        self.at = None      # the statement being worked on
        self.functions = {s["args"][0]: s for s in program if s["op"] == "define"}
        self.finished = False
        self.calling = {}
        self.ready = {}     # value -> the same with its inputs worked out
        from .native import Kinds
        # With None in a lesson, a function without a return gives None.
        self.nothing = any(b["op"] in ("nothing", "is_none") for b in every(self.program))
        self.scopes = {}    # what a value is on the brick, and the inputs of the function it calls
        try:
            self.kinds = Kinds(self.program)
        except ValueError:      # Check explains why this lesson does not fit the brick.
            self.kinds = None

        if self.kinds:
            self.check_names()

    def check_names(self):
        """Check both branches, including the bodies of functions the lesson calls."""
        pending = [s for s in self.program if s["op"] != "define"]
        seen = set()
        while pending:
            stack = pending.pop()
            inputs = parameters(stack["args"][1]) if stack["op"] == "define" else ()
            for b in every([stack]):
                if OPERATIONS[b["op"]]["kind"] not in ("value", "bool"):
                    statement = b
                if b["op"] == "variable":
                    name = b["args"][0]
                    if name not in inputs and name not in self.kinds.variables:
                        error = ValueError(f"assign {name} before using it")
                        error.block = statement
                        raise error
                if b["op"] in ("call", "result"):
                    name = b["args"][0]
                    if name in self.functions and name not in seen:
                        seen.add(name)
                        pending.append(self.functions[name])

    def kind(self, name, env):
        """What the brick keeps in a variable: numbers (n), yes/no (b) or text (t)."""
        if name in env:
            return env.kinds.get(name) if isinstance(env, Scope) else None
        return self.kinds and self.kinds.variables.get(name)

    def scope(self, v, env):
        """What this call or choice gives on the brick, and the kinds of the function's inputs."""
        kinds = env.kinds if isinstance(env, Scope) else {}
        key = id(v), *sorted((name, kind or "") for name, kind in kinds.items())
        if key not in self.scopes:
            answer, inner = {}, {}
            if self.kinds and v["op"] in ("call", "result"):
                inner = self.kinds.call(v, kinds, (), answer)
            elif self.kinds:
                answer["the answer"] = self.kinds.of(v, kinds)
            self.scopes[key] = answer.get("the answer"), inner
        return self.scopes[key]

    def evaluate(self, v, env, depth):
        """A value that may call the program's own functions, which can take time."""
        if not self.calls(v):
            return self.value(v, env)
        op, args = v["op"], v["args"]
        if op in ("and", "or", "choose"):
            first = yield from self.evaluate(args[0], env, depth)
            if op == "choose":
                return kept((yield from self.evaluate(args[1 if first else 2], env, depth)), self.scope(v, env)[0])
            return bool(first and (yield from self.evaluate(args[1], env, depth))) if op == "and" else bool(
                first or (yield from self.evaluate(args[1], env, depth)))
        a = []
        for x in args:
            a.append((yield from self.evaluate(x, env, depth)))
        if op == "result":
            at = self.at
            result = yield from self.function(a, depth, self.scope(v, env))
            self.at = at
            return result
        return self.value(self.worked_out(v, a), env)

    def worked_out(self, v, a):
        """This value with finished inputs. It stays one object, which "changed by" needs."""
        out = self.ready.setdefault(id(v), {"op": v["op"]})
        out["args"] = a
        return out

    def calls(self, v):
        """Does this value call one of the program's own functions?"""
        if not isinstance(v, dict):
            return False
        if id(v) not in self.calling:
            self.calling[id(v)] = v["op"] == "result" or any(map(self.calls, v["args"]))
        return self.calling[id(v)]

    def function(self, a, depth, scope):
        """Run a function and return what it gives back."""
        answer, kinds = scope
        if a[0] not in self.functions:
            raise ValueError(f"Define {a[0]} first")
        fn = self.functions[a[0]]
        args = parameters(fn["args"][1])
        vals = a[1] if isinstance(a[1], tuple) else (a[1],) if args else ()
        if len(args) != len(vals):
            raise ValueError(f"{a[0]} expects {len(args)} inputs")
        env = Scope((name, kept(v, kinds.get(name))) for name, v in zip(args, vals))
        env.kinds = kinds
        end = yield from self.execute(fn["body"], env, depth + 1)
        return kept(end[1], answer) if isinstance(end, tuple) else (
            None if self.nothing and answer != "b" else EMPTY[answer])

    def value(self, v, env):
        if not isinstance(v, dict):
            return v
        op, args = v["op"], v["args"]
        if op == "and":
            return bool(self.value(args[0], env) and self.value(args[1], env))
        if op == "or":
            return bool(self.value(args[0], env) or self.value(args[1], env))
        if op == "choose":
            return kept(self.value(args[1 if self.value(args[0], env) else 2], env), self.scope(v, env)[0])
        a = [self.value(x, env) for x in args]
        if op in BINARY:
            if op == "plus" and any(isinstance(x, str) for x in a):
                if not all(isinstance(x, str) for x in a):
                    raise ValueError("Use str() to put a number in text")
                return (text(a[0]) + text(a[1]))[:TEXT_LIMIT]
            if op in ("plus", "minus", "multiply", "divide", "mod"):
                return number(BINARY[op](*map(count, a)))
            if any(isinstance(x, str) for x in a):
                if op != "equal":
                    raise ValueError("Compare a number with a number")
                return all(isinstance(x, str) for x in a) and text(a[0]) == text(a[1])
            if None in a and op != "equal":
                raise ValueError("None is not a number")
            return BINARY[op](*a)
        if op == "not":
            return not a[0]
        if op in ("nothing", "is_none"):
            return a[0] is None if a else None
        if op == "bits":
            return BITS[a[0]](*(integer(count(x), -1e9, 1e9) for x in a[1:]))
        if op in ("gcd", "power_mod"):
            return (math.gcd if op == "gcd" else power_mod)(*(integer(count(x), -1e9, 1e9) for x in a))
        if op in ("letter", "part"):
            words, where = a[op == "letter"], a[:1] if op == "letter" else a[1:]
            if not isinstance(words, str):
                raise ValueError("Use text here, not a number")
            words, where = text(words), [integer(x, -1e9, 1e9) for x in where]
            if op == "part":
                return words[max(where[0], 1) - 1:max(where[1], 0)]
            return words[self.position(where[0], len(words)) - 1]
        if op in ("to_number", "inside"):
            if not all(isinstance(x, str) for x in a):
                raise ValueError("Use text here, not a number")
            return text(a[0]) in text(a[1]) if op == "inside" else number(to_number(text(a[0]), a[1]))
        if op == "members":
            items = parted(self.lists.get(a[0], []), a[1])
            return ("{" + ", ".join(map(piece, items)) + "}")[:TEXT_LIMIT] if items else "set()"
        if op in ("pair", "pair_of"):
            values = a if op == "pair" else self.lists.get(a[0], [])
            if len(values) != 2:
                raise ValueError("A pair has two values")
            return pair(*(text(x) if isinstance(x, str) else x for x in values))
        if op == "unpair":
            return unpair(a[1])[a[0] - 1]
        if op == "groups":
            keys, starts, items = (self.lists.get(name, []) for name in a[:3])
            keys = parted(keys, a[3])
            lists = (items[first - 1:last - 1] for first, last in zip(starts, [*starts[1:], len(items) + 1]))
            return ("{" + ", ".join(f"{piece(key)}: {spelled(x)}" for key, x in zip(keys, lists)) + "}")[:TEXT_LIMIT]
        if op == "random":
            return self.rng.randint(*(integer(x, -1000000, 1000000) for x in a))
        if op == "join":
            return (text(a[0]) + text(a[1]))[:TEXT_LIMIT]
        if op == "length":
            return len(text(a[0]))
        if op == "power":
            return number(power(*map(count, a)))
        if op in ("least", "most"):
            return (min if op == "least" else max)(map(count, a))
        if op == "trunc":
            return math.trunc(count(a[0]))
        if op == "decimals":
            return f"{count(a[0]) + 0:{a[1]}}"
        if op == "copies":
            return (text(a[0]) * max(0, integer(a[1], -1e9, 1e9)))[:TEXT_LIMIT] if isinstance(a[0], str) else (
                number(a[0] * a[1]))
        if op in ("total", "lowest", "highest"):
            items = [count(x) for x in flat(self.lists.get(a[0], []))]
            if not items and op != "total":
                raise ValueError("The list has 0 items")
            return number(sum(items)) if op == "total" else (min if op == "lowest" else max)(items)
        if op in ("contains", "find", "occurs"):
            wanted = text(a[0]) if isinstance(a[0], str) else a[0]
            items = [text(x) if isinstance(x, str) else x for x in self.lists.get(a[1], [])]
            if op == "find" and wanted not in items:
                raise ValueError("This value is not in the list")
            return wanted in items if op == "contains" else items.count(wanted) if op == "occurs" else (
                items.index(wanted) + 1)
        if op == "round":
            return math.floor(count(a[0]) + .5)
        if op == "math":
            return number(MATH[a[0]](count(a[1])))
        if op == "atan2":
            return math.degrees(math.atan2(*map(count, a)))
        if op == "pairs":
            keys, items = (self.lists.get(name, []) for name in a[:2])
            pairs = zip(parted(keys, a[2]), items)
            return ("{" + ", ".join(f"{piece(key)}: {piece(x)}" for key, x in pairs) + "}")[:TEXT_LIMIT]
        if op == "dot":
            x, y = (flat(self.lists.get(name, [])) for name in a)
            fitting(len(x), len(y))
            return number(sum(map(operator.mul, x, y)))
        if op in ("cell", "columns"):
            rows = self.lists.get(a[-1], [])
            row = rows[self.position(a[0], len(rows)) - 1]
            return row[self.position(a[1], len(row)) - 1] if op == "cell" else len(row)
        if op == "args":
            values = (a[0],) + (a[1] if isinstance(a[1], tuple) else (a[1],))
            if len(values) > 24 or any(isinstance(v, (list, tuple)) for v in values):
                raise ValueError("Use up to 24 simple inputs")
            return values
        if op == "variable":
            return self.stored(a[0], env)
        if op in ("size", "items", "item"):
            items = self.lists.get(a[-1], [])
            if op == "item":
                return items[self.position(a[0], len(items)) - 1]
            return len(items) if op == "size" else spelled(items)
        if op == "timer":
            return round(self.device.now - self.timer, 6)
        if op in ("degrees", "speed"):
            return self.device.read(op, a[0]) - self.zeros.get(a[0], 0) if op == "degrees" else self.device.read(op, a[0])
        if op in ("button", "button_is"):
            button = integer(self.device.read("button"), 0, 5)
            return button if op == "button" else (BUTTONS[button] == a[0]) == (a[1] == "pressed")
        if op == "rgb":
            return self.device.read(f"rgb_{a[0]}", integer(a[1], 1, 4))
        if op not in SENSORS:
            raise ValueError(f"{op} is not on the virtual brick")
        p = integer(a[2 if op == "remote_is" else 0], 1, 4)
        if op in ("remote", "remote_is", "beacon_heading", "beacon_distance"):
            channel, kind = integer(a[-1], 1, 4), "remote" if op == "remote_is" else op
            # Channel one keeps the short name.
            code = self.device.read(kind if channel == 1 else f"{kind}_{channel}_", p)
            return code if op != "remote_is" else (code in HELD[a[0]]) == (a[1] == "pressed")
        kind = {"pressed": "touch", "light_is": "reflection", "ambient_is": "ambient",
                "distance_is": "distance", "color_is": "color", "angle_is": "angle"}.get(op, op)
        val = self.device.read(kind, p)
        if op == "pressed":
            return bool(val) == (a[1] == "pressed")
        if op == "color_is":
            return COLORS[integer(val, 0, 7)] == a[1]
        if kind == "reflection":
            lo, hi = self.levels.get(p, (0, 100))
            if lo >= hi:
                raise ValueError("Set the reflection minimum below the maximum")
            val = max(0, min(100, math.floor((val - lo) * 100 / (hi - lo) + .5)))
        if kind == "distance":
            val /= {"cm": 10, "mm": 1, "inches": 25.4}[a[-1]]
        if op.endswith("_is"):
            number(a[2])
        if kind == "angle":
            val -= self.zeros.get(p, 0)
            if op == "angle_is" and a[1] == "changed by":
                key = (self.current, id(v))
                base = self.origins.setdefault(key, val)
                if abs(val - base) >= abs(a[2]):
                    self.origins[key] = val
                    return True
                return False
        if op.endswith("_is"):
            return COMPARE[a[1]](val, a[2])
        return val

    def condition(self, b, env, depth=0):
        """The condition of a "wait until" or an event."""
        op, a = b["op"], []
        for x in b["args"]:
            a.append((yield from self.evaluate(x, env, depth)))
        if op == "when_timer":
            return self.device.now - self.timer > a[0]
        if op in TESTS:
            return self.value(self.worked_out(self.tests[id(b)], a), env)
        return a[0]

    def stored(self, name, env):
        if name in env:
            return env[name]
        if self.kinds and name not in self.kinds.variables:     # Check refuses this lesson too.
            raise ValueError(f"assign {name} before using it")
        return self.variables.get(name, EMPTY[self.kind(name, env)])

    @staticmethod
    def position(value, size, extra=0):
        """The number of an item, counted from 1."""
        value = integer(value, -1e9, 1e9)
        if not 1 <= value <= size + extra:
            raise ValueError(f"The list has {size} items")
        return value

    def motion(self, op, a, wheels=None):
        d = self.device
        if op in ("motor_speed", "motor_brake", "reset_degrees", "motor_stop"):
            for p in a[0]:
                if op == "motor_speed":
                    self.motor_speed[p] = number(a[1], -100, 100)
                elif op == "motor_brake":
                    d.brakes[p] = a[1]
                elif op == "reset_degrees":
                    self.zeros[p] = d.read("degrees", p)
                else:
                    d.stop(p)
            return 0
        if op == "wheels":
            if a[0] == a[1]:
                raise ValueError("Choose different left and right motors")
            self.wheels = wheel_setting(*a)
            return 0
        if op == "move_speed":
            self.move_speed = number(a[0], -100, 100)
            return 0
        if op == "move_brake":
            for p in self.wheels[0]:
                d.brakes[p] = a[0]
            return 0
        if op == "stop_moving":
            d.stop((wheels or self.wheels)[0])
            return 0
        if op == "motor_to":
            speed = number(a[2], 1, 100)
            left = number(a[1], -1000000, 1000000) - (d.read("degrees", a[0]) - self.zeros.get(a[0], 0))
            if not left:
                return 0
            d.motor(a[0], [math.copysign(speed, left)], abs(left) / (speed * 10))
            return abs(left) / (speed * 10)
        travel = None
        if op.startswith("motor"):
            ports = a[0]
            if op in ("motor", "motor_start"):
                vs = [self.motor_speed[p] * (1 if a[1] == "clockwise" else -1) for p in ports]
            else:
                vs = [number(a[-1], -100, 100)] * len(ports)
            if op in ("motor", "motor_at"):
                travel = a[2:4] if op == "motor" else a[1:3]
        else:
            ports, sign = wheels or self.wheels
            if op in ("tank", "start_tank"):
                vs = [number(v, -100, 100) for v in a[-2:]]
                if op == "tank":
                    travel = a[:2]
            else:
                turn, speed = a[0], self.move_speed
                if op == "move":
                    turn, speed = 0, speed * (1 if a[0] == "forward" else -1)
                elif op in ("drive", "start_drive"):
                    speed = a[-1]
                vs = speeds(turn, speed)
                if op in ("move", "drive", "steer"):
                    travel = a[1:3]
            if sign < 0:
                vs = [-v for v in vs]
        if op.startswith("motor") and travel and travel[1] != "seconds":
            # Each motor turns the whole angle. A slower one just needs longer.
            groups = {}
            for p, v in zip(ports, vs):
                groups.setdefault(v, []).append(p)
            times = {v: travel_time(*travel, abs(v)) for v in groups}
            for v, group in groups.items():
                d.motor("".join(group), [v] * len(group), times[v])
            return max(times.values())
        duration = travel_time(*travel, max(map(abs, vs))) if travel else None
        d.motor(ports, vs, duration, op == "motor_power")
        return duration or 0

    def effect(self, op, a, env):
        d = self.device
        if OPERATIONS[op].get("family") in ("motor", "movement"):
            return self.motion(op, a)
        if op == "set":
            name, val = a
            (env if name in env else self.variables)[name] = kept(val, self.kind(name, env))
        elif op == "sort":
            items = self.lists.setdefault(a[0], [])
            if any(isinstance(x, str) for x in items):
                raise ValueError("Only numbers can be sorted")
            if None in items:
                raise ValueError("None is not a number")
            items.sort(reverse=a[1])
        elif op in ("append", "delete", "delete_all", "insert", "replace"):
            name = a[1] if op == "replace" else a[-1]
            items = self.lists.setdefault(name, [])
            if op in ("append", "insert", "replace"):
                at = 2 if op == "replace" else 0
                if a[at] is not None and not isinstance(a[at], (str, int, float)):
                    raise ValueError("Store numbers or text in lists")
                a = [*a[:at], kept(a[at], self.kinds and self.kinds.lists.get(name)), *a[at + 1:]]
            if op == "append":
                items.append(a[0])
            elif op == "insert":
                items.insert(self.position(a[1], len(items), 1) - 1, a[0])
            elif op == "delete_all":
                items.clear()
            elif op == "delete":
                items.pop(self.position(a[0], len(items)) - 1)
            else:
                items[self.position(a[0], len(items)) - 1] = a[2]
            if len(items) > LIST_LIMIT:
                raise ValueError("List is full")
        elif op in TABLE_STEPS:
            self.table(op, a)
        elif op == "fail":
            raise ValueError("Assertion failed" + (f": {text(a[0])}" if a[0] != "" else ""))
        elif op == "wait":
            return number(a[0], 0, 3600)
        elif op == "mark":
            d.log("mark", integer(a[0], 1, MAX_MARK))
        elif op == "reset_timer":
            self.timer = d.now
        elif op == "reset_angle":
            p = integer(a[0], 1, 4)
            self.zeros[p] = d.read("angle", p)
        elif op == "calibrate":
            p = integer(a[0], 1, 4)
            lo, hi = self.levels.get(p, (0, 100))
            x = d.read("reflection", p)
            self.levels[p] = {"minimum": (x, hi), "maximum": (lo, x), "reset": (0, 100)}[a[1]]
        elif op == "volume":
            self.volume = integer(a[0], 0, 100)
        elif op == "stop_sounds":
            d.sound(None, None, 0)
        elif op in ("sound", "start_sound", "beep", "start_beep", "note"):
            if op in ("sound", "start_sound"):
                hz, duration = SOUNDS[a[0]]
            else:
                hz = (round(440 * 2 ** ((integer(a[0], 0, 127) - 69) / 12)) if op == "note"
                      else integer(a[0], 250, 10000))
                duration = number(a[1], .001, 60) if len(a) == 2 else None
            d.sound(hz, duration, self.volume)
            return 0 if op.startswith("start") else duration
        elif op == "print":
            d.print(a[0])
        elif op in ("write", "draw", "clear", "led", "image", "image_for", "line", "pixel"):
            if op in ("line", "pixel"):
                for i, value in enumerate(a):
                    integer(value, 0, 127 if i % 2 else 177)
            if op == "write":
                a = [a[0], 0, (integer(a[1], 1, 12) - 1) * 10, "normal"]
            if op == "draw":
                integer(a[1], 0, 177)
                integer(a[2], 0, 127)
            d.display(op, a)
            return a[1] if op == "image_for" else 0
        else:
            raise ValueError(f"{op} is not on the virtual brick")
        return 0

    def table(self, op, a):
        """Steps with whole tables and arrays. A table is a list of rows here."""
        if op == "put":
            row, column, name, value = a
            items = self.lists.setdefault(name, [])
            items = items[self.position(row, len(items)) - 1]
            items[self.position(column, len(items)) - 1] = kept(value, self.kinds and self.kinds.lists.get(name))
            return
        if op == "full":
            value, rows, columns = count(a[0]), *(integer(x, 0, LIST_LIMIT) for x in a[1:3])
            out = [[value] * columns for _ in range(rows)]
        elif op == "identity":
            size = integer(a[0], 0, LIST_LIMIT)
            out = [[int(i == j) for j in range(size)] for i in range(size)]
        elif op in ("row", "set_row", "delete_row"):
            rows = self.lists.setdefault(a[1], [])
            at = self.position(a[0], len(rows)) - 1
            if op == "delete_row":
                rows.pop(at)
                return
            if op == "row":
                out = rows[at][:]
            else:
                source = self.lists.get(a[2], [])
                self.even(source, rows)
                rows[at] = [kept(x, self.kinds and self.kinds.lists.get(a[1])) for x in source]
                return
        elif op == "add_row":
            source, rows = self.lists.get(a[0], []), self.lists.setdefault(a[1], [])
            self.even(source, rows)
            rows.append([kept(x, self.kinds and self.kinds.lists.get(a[1])) for x in source])
            out = rows
        else:
            x = self.lists.get(a[op in ("combine", "spread")], [])
            if op == "copy_array":
                out = [row[:] if isinstance(row, list) else row for row in x]
            elif op == "transpose":
                out = [list(column) for column in zip(*x)]
            elif op == "matmul":
                out = matmul(x, self.lists.get(a[1], []))
            elif op == "solve":
                out = solve(x, self.lists.get(a[1], []))
            elif op == "combine":
                y = self.lists.get(a[2], [])
                fitting(outline(x), outline(y))
                out = like([number(BINARY[a[0]](*map(count, pair))) for pair in zip(flat(x), flat(y))], x)
            else:
                work, value = SPREAD.get(a[0]) or BINARY[a[0]], count(a[2])
                out = like([number(work(count(y), value)) for y in flat(x)], x)
        if len(flat(out)) > LIST_LIMIT:
            raise ValueError("List is full")
        self.lists[a[-1]] = out

    @staticmethod
    def even(source, rows):
        if not source or rows and len(source) != len(rows[0]):
            raise ValueError("Give each row the same number of items")

    def busy(self, stack):
        return self.active.get(id(stack)) in self.tasks

    def spawn(self, stack, skip=0):
        if len(self.tasks) >= 64:
            raise ValueError("Too many active stacks")
        self.seq += 1
        self.active[id(stack)] = self.seq
        body = stack["body"][skip:] if skip else stack["body"]
        self.tasks[self.seq] = (self.execute(body, {}, 0), self.device.now)
        return self.seq

    def execute(self, body, env, depth):
        """Run a body. Return "break", "continue", (return, value) or None at its end."""
        if depth > 100:
            raise ValueError("Too many nested calls")
        for b in body:
            op, self.at = b["op"], b
            if op == "wait_until" or op in TESTS:
                if op in TESTS:
                    self.tests[id(b)] = dict(b, op=TESTS[op])
                while not (yield from self.condition(b, env, depth)):
                    yield .02
                    self.at = b
                continue
            if op in ("drive_until", "motor_until"):
                yield from self.move_until(b, env, depth)
                continue
            a = []
            # As in Python, "change" reads the old value before a function runs.
            old = self.stored(b["args"][0], env) if op == "change" else None
            for x in () if op == "until" else b["args"]:
                a.append((yield from self.evaluate(x, env, depth)))
            self.at = b
            if op == "change":
                op, a = "set", [a[0], self.value({"op": "plus", "args": [old, a[1]]}, env)]
            if op in ("break", "continue"):
                return op
            if op in ("return", "leave"):
                return "return", a[0] if a else 0
            if op in ("if", "if_else"):
                end = yield from self.execute(b["body"] if a[0] else b.get("otherwise", []), env, depth + 1)
                if end:
                    return end
            elif op in ("repeat", "forever", "until"):
                count = integer(a[0], -1e9, 100000) if op == "repeat" else None
                while count is None or count > 0:
                    self.at = b
                    if op == "until":
                        if (yield from self.evaluate(b["args"][0], env, depth)):
                            break
                    started = self.device.now
                    end = yield from self.execute(b["body"], env, depth + 1)
                    if end == "break":
                        break
                    if isinstance(end, tuple):
                        return end
                    if count is not None:
                        count -= 1
                    # A loop that watches the robot leaves time in every round, as on the EV3.
                    spent = self.device.now - started
                    quick = op == "repeat" or self.pace[id(b)] == CALCULATES
                    yield 0 if quick else max(0, .02 - spent) if op == "until" or not spent else 0
            elif op == "call":
                yield from self.function(a, depth, self.scope(b, env))
            elif op in ("broadcast", "broadcast_wait"):
                # A receiver starts again, even when it still works on an earlier message.
                heard = [s for s in self.program
                         if s["op"] == "receive" and self.value(s["args"][0], {}) == a[0]]
                for s in heard:
                    self.tasks.pop(self.active.get(id(s)), None)
                children = [self.spawn(s) for s in heard]
                if self.current and self.current not in self.tasks:
                    return
                while op == "broadcast_wait" and any(t in self.tasks for t in children):
                    yield .02
            elif op == "stop":
                if a[0] == "exit program":
                    self.finished = True
                if a[0] == "this stack":
                    self.tasks.pop(self.current, None)
                else:
                    self.tasks.clear()
                return
            elif op == "stop_others":
                self.tasks = {task: work for task, work in self.tasks.items() if task == self.current}
            else:
                delay = self.effect(op, a, env)
                if delay:
                    yield delay
                    continue
            yield 0

    def move_until(self, b, env, depth):
        """Move until the condition is true. Changed speed or steering takes effect on the way."""
        op, a = b["op"], b["args"]
        if op == "drive_until":
            condition, *inputs = a
            start, stop, ports = "start_drive", "stop_moving", []
        else:
            condition, inputs = a[1], a[2:]
            start, stop, ports = "motor_start_at", "motor_stop", a[:1]
        sent = wheels = None
        while not (yield from self.evaluate(condition, env, depth)):
            wanted = []
            for x in inputs:
                wanted.append((yield from self.evaluate(x, env, depth)))
            self.at = b
            if wanted != sent:
                # Another stack can choose other wheels meanwhile. These ones keep driving and stop.
                wheels = wheels or self.wheels
                self.motion(start, ports + wanted, wheels)
                sent = wanted
            yield .02
            self.at = b
        self.at = b
        self.motion(stop, ports, wheels)

    def watch(self, hats):
        """Start a stack when its condition becomes true, unless it is still running."""
        for s in hats:
            self.at = s
            hit = bool((yield from self.condition(s, {})))
            if hit and not self.edge.get(id(s), False) and not self.busy(s):
                self.spawn(s)
            self.edge[id(s)] = hit

    def proceed(self, work):
        """Go on until the next pause and return when that ends, or None at the end."""
        self.operations += 1
        if self.operations > 1_000_000:
            error = ValueError("Simulation step limit reached")
            error.block = self.at
            raise error
        try:
            return self.device.now + next(work)
        except (ValueError, TypeError, ArithmeticError) as error:
            error.block = self.at
            raise
        except StopIteration:
            return None

    def run(self, seconds=10):
        self.tests = {id(s): dict(s, op=TESTS[s["op"]]) for s in self.program if s["op"] in TESTS}
        hats = [s for s in self.program if s["op"] not in ("start", "define", "receive")]
        first, prefix = event_initializers(self.program)
        for b in prefix:
            self.effect(b["op"], b["args"], {})
        for s in self.program:
            if s["op"] == "start":
                self.spawn(s, len(prefix) if s is first else 0)
        device = self.device
        watching, again = None, 0
        try:
            while not self.finished and device.now <= seconds:
                self.current = 0
                while hats and not self.finished and (again is None or again <= device.now + 1e-8):
                    watching = watching or self.watch(hats)
                    again = self.proceed(watching)
                    if again is None:
                        watching = None
                        break
                if not self.tasks and not hats:
                    self.finished = True
                    break
                for task in list(self.tasks):
                    if self.finished or task not in self.tasks:
                        continue
                    gen, due = self.tasks[task]
                    self.current = task
                    while task in self.tasks and due <= device.now + 1e-8:
                        due = self.proceed(gen)
                        if due is None:
                            self.tasks.pop(task, None)
                            break
                        if task in self.tasks:
                            self.tasks[task] = (gen, due)
                if not self.tasks and not hats:
                    self.finished = True
                if not self.finished:
                    if device.now >= seconds:
                        break
                    due = min((t for t in (again or 0, *(t for _, t in self.tasks.values())) if t > device.now + 1e-8),
                              default=seconds)
                    device.advance(min(.02, seconds - device.now, due - device.now))
        finally:
            device.finish()
        return {"seconds": device.now, "complete": self.finished, "events": device.trace,
                "angles": {k: round(v, 2) for k, v in device.position.items()}, "display": device.screen,
                "led": device.light, "variables": self.variables, "lists": self.lists}
