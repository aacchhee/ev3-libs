"""The order of work in one line: the simulator shows what Python shows, or the reader asks for a line of its own."""

import random
from unittest import TestCase, main

from ev3libs import Lesson, from_python
from ev3libs.machine import text
from ev3libs.native import Kinds
from ev3libs.reader import Refusal

START = """def bump():
    global x
    x += 10
    return x
def get():
    return x * 2
def add(v):
    s.append(v)
    return v
def left():
    return len(s)
def total():
    return sum(s)
def pure(a):
    return a + 1
def renew():
    global s
    s = [7, 8]
    return 1
def both():
    return bump() + add(2)
def show(v):
    robot.write(v, 5)
    return v
def grow(q):
    q.append(4)
    return len(q)
def two():
    global y
    y += 1
    return x, y
def make():
    new = [x, y]
    return new
x = 1
y = 2
s = [3, 5, 7]
t = [1, 2]
"""
END = """robot.write(x, 9)
robot.write(y, 9)
robot.write(str(s), 9)
robot.write(str(t), 9)
"""
READS = ("x", "s[0]", "s[-1]", "len(s)", "sum(s)", "get()", "left()", "total()", "pure(x)")
RUNS = ("bump()", "add(4)", "add(x)", "renew()", "both()", "show(x)", "grow(s)", "s.pop()", "s.pop(0)", "x")
PAIRS = ("{} + {}", "({} or 1) - {}", "{} * ({} or 1)", "max({}, {})", "({} if x else {})", "s[({} + {}) % 2]",
         "(1 if {} in (x, {}) else 0)", "(1 if {} < {} else 0)", "pure({}) + pure({})")
LINES = ("x = {}", "x += {}", "y -= {}", "s[{} % 2] = {}", "s[{} % 2] += {}", "s.append({})", "robot.write({}, 1)",
         "robot.write(f'{{{}}} {{{}}}', 1)", "x = s.pop({} % 2)", "s = [{}, {}]", "s += [{}, {}]", "s = s + [{}]",
         "t = s + [{}]", "s.extend([{}, {}])", "s.insert({} % 3, {})", "x, y = {}, {}", "s[0], x = {}, {}",
         "x = y = {}", "x, y = two()", "t = make()", "del s[{} % 2]", "t = [{} for i in range({} % 3)]",
         "t = [{} for i in t]", "for i in range({} % 4, {} % 5):\n    robot.write(i, 2)",
         "for i in s + [{}]:\n    robot.write(i, 2)", "for i, k in enumerate(s, {}):\n    robot.write(i, 2)",
         "if {}:\n    robot.write(1, 1)", "while {} < 20 and x < 90:\n    x += 9",
         "robot.insert({}, {} % 2 + 1, 's')", "robot.replace({} % 2 + 1, 's', {})")


PART = 1 if __name__ == "__main__" else 5        # python -m tests.test_order goes through all of them


class Screen:
    """Enough of the robot to run a lesson as Python."""

    def __init__(self):
        self.lines, self.space, self.ticks = [], {}, 0

    def write(self, value, line=1):
        self.lines.append(str(value) if isinstance(value, (list, dict, set)) else text(
            value.item() if hasattr(value, "item") else value))

    def tick(self):
        self.ticks += 1
        if self.ticks > 100:
            raise RuntimeError("this never ends")

    def insert(self, value, i, name):
        self.space[name].insert(i - 1, value)

    def replace(self, i, name, value):
        self.space[name][i - 1] = value


def python(source):
    screen = Screen()
    screen.space.update(robot=screen)
    exec(source, screen.space)
    return screen.lines


def shown(source):
    result = Lesson(from_python(source)).simulate()
    return [text(e[2]) for e in result["events"] if e[1] == "write"]


class Order(TestCase):
    def compare(self, lines):
        kept = refused = 0
        for line in lines:
            source = START + line + "\n" + END
            try:
                expected = python(source)
            except (IndexError, ValueError):        # the lesson stops there
                continue
            try:
                found = shown(source)
            except Refusal as error:
                self.assertIn((error.code, error.params), (("StoreFirst", {}), ("Between", {}), ("ListUse", {"name": "in"})),
                              line)
                refused += 1
                continue
            kept += 1
            with self.subTest(line=line):
                self.assertEqual(found, expected)
        return kept, refused

    def test_every_pair_of_a_read_and_a_run(self):
        pairs = [pair.format(*both) for pair in PAIRS for a in READS for b in RUNS for both in ((a, b), (b, a))]
        kept, refused = self.compare(f"robot.write({pair}, 1)" for pair in pairs[::PART])
        self.assertGreater(kept, refused)

    def test_every_kind_of_line(self):
        lines = {line.format(a, b) for line in LINES for a in (*READS, *RUNS)
                 for b in ("x", "bump()", "s.pop()", "total()")}
        kept, refused = self.compare(sorted(lines)[::PART])
        self.assertGreater(kept, refused)

    def test_random_lines(self):
        chance = random.Random(3)

        def value(depth):
            if not depth or chance.random() < .3:
                return chance.choice((*READS, *RUNS, "y", "3"))
            return "(" + chance.choice(PAIRS).format(value(depth - 1), value(depth - 1)) + ")"

        self.compare(chance.choice(LINES).format(value(2), value(2)) for _ in range(1500 // PART))

    def test_usual_lines_need_no_line_of_their_own(self):
        for line in ("x = add(x)", "x += add(2)", "x = x + bump()", "y = total() / len(s)", "s[0] = total()",
                     "x = s.pop() + s.pop()", "x = s.pop(-1) + 1", "s.append(len(s) + add(1))", "x = pure(x) + bump()",
                     "x = robot.distance(4, 'cm') - show(2)", "x = show(1) + show(2)", "s[y - 2] += add(1)",
                     "x = robot.result('pure', x) + bump()",
                     "if robot.color() == 'red' and show(1) > 3:\n    x = 1", "t = [bump(), x]", "x, y = y, x"):
            with self.subTest(line=line):
                from_python(START + line + "\n")

    def test_the_line_that_needs_a_line_of_its_own_is_named(self):
        for line in ("robot.write(total() - s.pop(), 1)", "robot.write(left() * 100 + s.pop(), 1)",
                     "robot.write(get() + (bump() or 1), 1)", "s[bump() % 2] = x", "s.insert(bump() % 2, x)",
                     "t = s + [add(4)]", "s.extend([1, len(s)])", "y = s.pop(y)",
                     "robot.write(robot.timer() - (show(1) or 1), 1)", "robot.write(x + (robot.result('bump') or 1), 1)"):
            with self.subTest(line=line), self.assertRaises(Refusal) as caught:
                from_python(START + line + "\n")
            self.assertEqual((caught.exception.code, caught.exception.line), ("StoreFirst", 1 + START.count("\n")))


class Names(TestCase):
    """A name in a function is not the same thing as that name outside."""

    def test_an_input_or_a_name_of_its_own_can_be_called_like_a_text(self):
        for outside in ("'go'", "3", "True"):
            for body in ("return n * 2", "return 2 * n", "return n + n", "return n - 1", "m = n\n    return m * 2",
                         "m = 5\n    return m * n", "n += 1\n    return n * 2", "return max(n, 1) * 2",
                         "return int(n) + 1", "return -n", "return n * 2 if n > 1 else 0"):
                source = (f"n = {outside}\nm = {outside}\ndef f(n):\n    {body}\nrobot.write(f(4), 1)\n")
                with self.subTest(source=source):
                    self.assertEqual(shown(source), python(source))

    def test_a_number_set_once_is_not_the_input_with_its_name(self):
        source = "step = 5\ndef f(step):\n    for i in range(0, 10, 5):\n        robot.write(i + step, 1)\nf(2)\n"
        self.assertEqual(shown(source), python(source))
        with self.assertRaises(Refusal):
            from_python("step = 5\ndef f(step):\n    for i in range(0, 10, step):\n        robot.write(i, 1)\nf(2)\n")


class Events(TestCase):
    def test_first_poll_sees_initial_numbers_but_not_later_steps(self):
        source = """beats = 60
tempo = 120
robot.wait(1)
tempo = 60
with robot.when_timer(beats / tempo):
    robot.write('go', 2)
"""
        lesson = Lesson.from_python(source)
        self.assertTrue(lesson.compile())
        result = lesson.simulate(seconds=1.1)
        times = [e[0] for e in result["events"] if e[1] == "write"]
        self.assertEqual(len(times), 1)
        self.assertAlmostEqual(times[0], .5, delta=.021)
        self.assertEqual(result["variables"]["tempo"], 60)

    def test_first_poll_can_read_literal_lists(self):
        for literal, expected in (("[1, 2]", "2"), ("['x', 'y']", "'y'"), ("[False, True]", "True")):
            source = f"""n = 2
with robot.when(n == 2 and {literal}[n - 1] == {expected}):
    robot.write('yes', 1)"""
            with self.subTest(literal=literal):
                lesson = Lesson.from_python(source)
                self.assertTrue(lesson.compile())
                events = lesson.simulate(seconds=.1)["events"]
                self.assertEqual(len([e for e in events if e[1] == "write" and "yes" in e]), 1)

    def test_synthetic_helpers_leave_initial_settings_first(self):
        for extra in ("x = [1, 2][n - 1]", "print(2, end='')"):
            for opening in ("n = 2\n", "with robot.start():\n    n = 2\n    "):
                with self.subTest(extra=extra, opening=opening):
                    source = opening + extra + "\nwith robot.when_timer(1 / n):\n    robot.write('go', 2)"
                    lesson = Lesson.from_python(source)
                    self.assertTrue(lesson.compile())
                    events = lesson.simulate(seconds=.6)["events"]
                    self.assertEqual(len([e for e in events if e[1] == "write" and "go" in e]), 1)

    def test_only_the_first_start_supplies_event_initializers(self):
        lesson = Lesson.from_python("""with robot.start():
    tempo = 120
    robot.wait(1)
with robot.start():
    score = 7
    score += 1
with robot.when_timer(60 / tempo):
    robot.write(score, 2)
""")
        self.assertTrue(lesson.compile())
        result = lesson.simulate(seconds=.7)
        self.assertEqual(result["variables"]["score"], 8)
        self.assertEqual(len([e for e in result["events"] if e[1] == "write"]), 1)

    def test_a_function_can_be_the_condition_of_an_event(self):
        for function, event in (
                ("def big():\n    global n\n    n += 1\n    return n > 3\n", "when(big())"),
                ("def big():\n    global seen\n    seen = robot.timer() > 1\n    return seen\n", "when(big())"),
                ("def big():\n    robot.wait(0.5)\n    return robot.timer() > 1\n", "when(not not big())"),
                ("def big():\n    return 1\n", "when_timer(big())"),
                ("def big():\n    return 1\n", "when_distance(4, '<', big(), 'cm')")):
            program = from_python(f"{function}\n\nwith robot.{event}:\n    robot.write('go', 2)\n")
            with self.subTest(event=event, function=function):
                Kinds(program)
                found = [e for e in Lesson(program).simulate(seconds=4)["events"] if e[1] == "write"]
                self.assertEqual(len(found), 1)


if __name__ == "__main__":
    main()
