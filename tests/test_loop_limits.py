"""Exercise real VM images, mock live replies and Studio without connecting to a brick."""

import struct
from unittest import TestCase
from unittest.mock import patch

from logic import Block
from outcomes import Result
from robot import Robot, brick_lesson, brick_method
from ev3libs import Lesson, from_python
from ev3libs.testing import simulate
from ev3libs.testing import fake_brick, run_both


def wait_for_press(r):
    while not r.pressed():
        r.wait(.01)
    r.beep(523)


class Helpers(Robot):
    @brick_method
    def nudge(self):
        self.motor("A", seconds=.1, speed=15)

    @brick_method
    def choose(self):
        if self.pressed(2):
            self.wait(.1)
        else:
            self.nudge()

    @brick_method(max_iterations=499)
    def watch(self):
        while not self.pressed():
            self.wait(.01)

    @brick_method(max_iterations=128)
    def short_watch(self):
        self.watch()


@patch("runner.time.sleep")
class LibraryLimits(TestCase):
    def test_counter_boundaries_and_terminal_test(self, _):
        self.assertEqual(brick_lesson(wait_for_press)()._loop_limits(), {1: 100})
        for bound in (1, 100, 101, 127, 128, 255, 256, 499, 500):
            with self.subTest(bound=bound):
                lesson = brick_lesson(wait_for_press, max_iterations=bound)()
                message = f"Loop limit hit ({bound})"
                self.assertIn(message, lesson.steps()[0])
                events, _fs = run_both(lesson, samples=[0]*bound + [100])
                self.assertEqual(events.count(("wait", 10)), bound)
                self.assertIn(("tone", 20, 523, 150), events)
                events, status, _log = simulate(lesson, samples=[0]*(bound+1) + [100])
                self.assertEqual(status[1:], [1, 0, Result.LOOP_LIMIT])
                self.assertEqual(events.count(("wait", 10)), bound)
                self.assertIn(("text", message), events)
                self.assertNotIn(("tone", 20, 523, 150), events)
                with self.assertRaises(RuntimeError) as error:
                    run_both(lesson, samples=[0]*(bound+1))
                self.assertEqual(str(error.exception), "step 1: " + message)
        for bound in (True, 0, 501, 500.0):
            for decorator in (brick_lesson, brick_method):
                with self.assertRaises(ValueError):
                    decorator(max_iterations=bound)

    def test_methods_get_the_smallest_bound_and_siblings_reuse_memory(self, _):
        @brick_lesson(robot=Helpers, max_iterations=500)
        def course(r):
            for i in range(2):
                r.wait(.01)
            r.short_watch()
            r.watch()
            for i in range(3):
                r.wait(.01)

        lesson = course()
        self.assertEqual(list(lesson._loop_limits().values()), [128, 499])
        single = brick_lesson(wait_for_press, max_iterations=500)()
        def size(r):
            return struct.unpack_from("<I", r.compile(), 24)[0]

        self.assertLess(size(brick_lesson(wait_for_press, max_iterations=127)()),
                        size(brick_lesson(wait_for_press, max_iterations=128)()))
        self.assertEqual(size(lesson), size(single))
        events, _fs = run_both(lesson, samples=[0]*128 + [100] + [0]*499 + [100])
        self.assertEqual(events.count(("wait", 10)), 2+128+499+3)
        for samples, expected in (([0]*129, 128), ([100]+[0]*500, 499)):
            with self.assertRaises(RuntimeError) as error:
                run_both(lesson, samples=samples)
            self.assertIn(f"Loop limit hit ({expected})", str(error.exception))

    def test_wide_counter_and_integer_increment_use_different_storage(self, _):
        @brick_lesson(max_iterations=500)
        def count(r):
            i = 0
            while i < 501:
                i += 1
                if i == 500:
                    break
            if i == 500:
                r.beep(700)

        events, _fs = run_both(count())
        self.assertIn(("tone", 20, 700, 150), events)

        @brick_lesson(max_iterations=500)
        def too_deep(r):
            while r.pressed():
                while r.pressed(2):
                    r.wait(.1)

        with self.assertRaisesRegex(ValueError, "500 iterations"):
            too_deep()

    def test_each_branch_and_nested_method_motion_is_capped(self, _):
        @brick_lesson(robot=Helpers, max_iterations=500)
        def hidden(r):
            while not r.pressed():
                for i in range(1):
                    r.choose()

        @brick_lesson(max_iterations=101)
        def direct(r):
            while not r.pressed():
                if r.pressed(2):
                    r.drive(.1)
                else:
                    r.wait(.1)

        for r in (hidden(), direct()):
            self.assertEqual(r._loop_limits(), {1: 100})
            self.assertIn("up to 100 drives", r.steps()[-1])
            events, status, _log = simulate(r, inputs={1: (16, [0]*101), 2: (16, [0]*100)})
            self.assertEqual(status[-1], Result.LOOP_LIMIT)
            self.assertEqual(events[-4:-2], [("stop", 0, r.motor_mask, 0), ("text", "Loop limit hit (100)")])
            self.assertEqual(sum(e[0] in ("sync", "time") for e in events), 100 if r.motor_mask == 1 else 0)

    def test_wait_inside_drive_restarts_and_counts_continue(self, _):
        @brick_lesson(max_iterations=500)
        def course(r):
            while not r.pressed(1):
                r.drive(.1)
                while not r.pressed(2):
                    r.wait(.01)
                    continue

        robot = course()
        self.assertEqual(list(robot._loop_limits().values()), [100, 500])
        samples = {1: (16, [0, 0, 100]), 2: (16, ([0]*500+[100])*2)}
        events, _fs = run_both(robot, mask=6, inputs=samples)
        self.assertEqual(events.count(("wait", 10)), 1000)
        self.assertEqual(sum(e[0] == "sync" for e in events), 2)
        events, status, _log = simulate(robot, inputs={1: (16, [0]), 2: (16, [0]*501)})
        self.assertEqual(status[1:], [3, 0, Result.LOOP_LIMIT])
        self.assertEqual(events[-4:-2], [("stop", 0, 6, 0), ("text", "Loop limit hit (500)")])
        with patch("robot.run_lesson") as run:
            robot.run_live(fake_brick(), allow_motion=True)
        self.assertGreaterEqual(run.call_args.args[-1], 100*501*1000)
        robot.drive(.1)
        with self.assertRaisesRegex(ValueError, "100 drive calls"):
            robot.compile()

    def test_nested_motion_and_both_arms_still_charge_all_drives(self, _):
        @brick_lesson(max_iterations=500)
        def two(r):
            while not r.pressed():
                if r.pressed(2):
                    r.motor("A", seconds=.2, speed=10)
                else:
                    r.drive(.2)

        @brick_lesson(max_iterations=500)
        def nested(r):
            while r.pressed():
                while r.pressed(2):
                    r.drive(.1)

        with self.assertRaisesRegex(ValueError, "100 drive calls"):
            two()
        with self.assertRaisesRegex(ValueError, "100 iterations"):
            nested()

WAIT = """while not robot.pressed(1):
    robot.wait(.01)
robot.beep(523, .15)
"""


UNTIL_TOUCH = "{start}\nwhile not robot.pressed(1):\n    robot.wait(.01)\nrobot.beep(523, .1)\n"


class PythonLoops(TestCase):
    """Python loops run until their condition is met."""

    def test_a_late_touch_still_ends_the_loop(self):
        for start in ("robot.wait(0)", "robot.start_drive(0, 20)", "robot.motor_start_at('A', 10)"):
            with self.subTest(start):
                lesson = Lesson(from_python(UNTIL_TOUCH.format(start=start)))
                run = lesson.simulate({"touch1": [[40, 1]]}, seconds=60)
                self.assertTrue(run["complete"])
                self.assertAlmostEqual(run["seconds"], 40.1, delta=.1)
                self.assertNotIn(b"Loop limit", lesson.compile())

    def test_a_loop_without_an_end_keeps_running(self):
        lesson = Lesson(from_python(UNTIL_TOUCH.format(start="robot.start_drive(0, 20)")))
        self.assertFalse(lesson.simulate(seconds=30)["complete"])
        # The motors are known, so Run on robot can stop them when the program ends.
        self.assertEqual(lesson.robot().motor_mask, 6)

    def test_calculating_takes_no_time_and_watching_does(self):
        count = "n = 0\nwhile n < 1500:\n    n += 1\n"
        self.assertEqual(Lesson(from_python(count)).simulate()["seconds"], 0)
        watch = "n = 0\nwhile robot.timer() < 1:\n    n += 1\n"
        self.assertEqual(Lesson(from_python(watch)).simulate()["variables"]["n"], 50)

    def test_yes_and_no_in_a_list_add_up_as_one_and_zero(self):
        lesson = Lesson(from_python("s = []\ns.append(robot.pressed(1))\ns.append(1 > 0)\ns.append(True)\n"
                                    "robot.write(sum(s) * 100 + max(s) * 10 + min(s), 1)"))
        self.assertEqual([e[2] for e in lesson.simulate()["events"] if e[1] == "write"], [210])
        self.assertTrue(lesson.robot().compile())

    def test_yes_counts_as_one_where_the_brick_stores_numbers(self):
        for source, shown in (("s = [3, True, 2]\nrobot.write(max(s[1], 0) + int(s[1]) + s[1], 1)", 3),
                              ("s = [3, True, 2]\ns.sort()\nrobot.write(s[0], 1)", 1),
                              ("x = 5\nx = 2 > 1\nrobot.write(x + 1, 1)", 2),
                              ("x = 5\nx += 2 > 1\nrobot.write(x, 1)", 6)):
            with self.subTest(source):
                lesson = Lesson(from_python(source))
                self.assertEqual([e[2] for e in lesson.simulate()["events"] if e[1] == "write"], [shown])
                self.assertTrue(lesson.robot().compile())

    def test_the_simulator_stores_what_the_brick_stores(self):
        yes, touch = dict(op="greater", args=[2, 1]), "robot.pressed(1)"
        for source, shown in ((f"s = []\ns.append({touch})\ns.append(1 > 2)\ns.sort()\nrobot.write(s[0], 1)", False),
                              (f"robot.write(x, 1)\nx = {touch}", False),
                              ("robot.write(x, 1)\nx = 'a'", "0"),
                              (f"def f(a):\n    robot.write(a, 1)\n    a = 5\nf({touch})", 1),
                              (f"def f(a):\n    if a > 1:\n        return {touch}\n    return 7\nrobot.write(f(2), 1)", 1),
                              (f"robot.write({touch} if robot.timer() < 9 else 5, 1)", 1),
                              (f"x = 5\nb = {touch}\nx += b\nrobot.write(x + b, 1)", 7),
                              ("def f(t):\n    t += 'b'\n    robot.write(t, 1)\nf('a')", "ab"),
                              ("def f():\n    global a\n    a = 10\n    return 1\na = 3\na += f()\nrobot.write(a, 1)", 4)):
            with self.subTest(source):
                lesson = Lesson(from_python(source))
                value = next(e[2] for e in lesson.simulate(dict(touch1=1))["events"] if e[1] == "write")
                self.assertEqual((type(value), value), (type(shown), shown))
                self.assertTrue(lesson.robot().compile())
        # A step from the blocks adds yes as 1 too, and Python can be written back from it.
        self.assertEqual(from_python("x += 2 > 1")[0]["body"], [dict(op="change", args=["x", yes])])

    def test_a_variable_without_any_value_is_named_by_both(self):
        lesson = Lesson(from_python("robot.write(x, 1)"))
        for run in (lesson.simulate, lambda: lesson.robot().compile()):
            with self.assertRaisesRegex(ValueError, "assign x before using it"):
                run()

    def test_an_emptied_list_does_not_change_the_wheels(self):
        source = "robot.wheels('A', 'D')\nrobot.drive(1, speed=20)\n"
        for first in ("", "robot.delete_all('s')\n"):
            robot = Lesson(from_python(first + source + "robot.write(robot.size('s'), 1)")).robot()
            robot.compile()
            self.assertEqual(robot.motor_mask, 9)

    def test_two_spellings_of_a_letter_are_one_name(self):
        program = from_python("Za\u0308hler = [1, 2]\nrobot.write(robot.size('Za\u0308hler'), 1)")
        self.assertEqual([e[2] for e in Lesson(program).simulate()["events"] if e[1] == "write"], [2])

    def test_a_value_that_is_no_number_is_named(self):
        yes = dict(op="greater", args=[2, 1])
        for step, kind in ((dict(op="write", args=[dict(op="most", args=["a", 2]), 1]), "text"),
                           (dict(op="wait", args=[yes]), "yes/no")):
            with self.subTest(step):
                lesson = Lesson([dict(op="start", args=[], body=[step])])
                for run in (lesson.simulate, lambda: lesson.robot().compile()):
                    with self.assertRaisesRegex(ValueError, "Use a number here, not .*" + kind):
                        run()

    def written(self, source):
        lesson = Lesson(from_python(source))
        self.assertTrue(lesson.robot().compile())
        return [e[2] for e in lesson.simulate()["events"] if e[1] == "write"]

    def test_and_or_give_one_of_the_two_values(self):
        for value, shown in (("1 + (a or b)", 6), ("max(a or b, 3)", 5), ("(a and 7) * 2", 14), ("-(a or b)", -5),
                             ("(a or b) > 3", True), ("(a or b) == 5", True), ("s.index(b or 4)", 1), ("int(a or b)", 5),
                             ("bool(a or b)", True), ("abs(b or -4)", 4)):
            with self.subTest(value):
                self.assertEqual(self.written(f"a = 5\nb = 0\ns = [3, 4]\nrobot.write({value}, 1)"), [shown])
        self.assertEqual(self.written("a = 5\nb = 0\nn = 10\nn += a or b\nrobot.write(n, 1)"), [15])
        self.assertEqual(self.written("a = 5\nb = 0\ns = []\ns.append(a or b)\nrobot.write(s[0], 1)"), [5])

    def test_a_function_runs_as_often_as_in_python_and_in_the_same_order(self):
        look = "def look(n):\n    robot.write(n, 9)\n    return n\nx = 0\n"
        for line, shown in (("x = bool(look(2) or x)", [2]), ("x = bool(x or look(0))", [0]), ("x = look(0) or look(3)", [0, 3]),
                            ("x = look(2) or look(3)", [2]), ("if not (look(0) or x):\n    robot.write('no', 1)", [0, "no"]),
                            ("while not (look(4) or x):\n    x += 1", [4]), ("x = (look(2) or 1) + look(5)", [2, 5]),
                            ("x = x or look(0) or look(1)", [0, 1]), ("x = x or look(3) or look(1)", [3]),
                            ("s = [1, 2]\nx = x and s.pop()\nrobot.write(len(s), 1)", [2])):
            with self.subTest(line):
                self.assertEqual(self.written(look + line), shown)
        # What would run too often, too early or without a reason is refused.
        for line in ("x = look(5) + (look(2) or 1)", "while (look(2) or 1) > x:\n    x += 1",
                     "robot.wait_until((look(2) or 1) > 0)", "x = 0 < (look(2) or 1) < 5", "x = x in (1, look(2))"):
            with self.subTest(line), self.assertRaisesRegex(ValueError, "Store the .*value"):
                from_python(look + line)

    def test_a_value_is_read_before_a_function_changes_it(self):
        start = ("def bump():\n    global x\n    x += 10\n    return x\nx = 1\ns = [3, 5]\n")
        for line, shown in (("robot.write(x + bump(), 1)", 12), ("robot.write(bump() - x, 1)", 0), ("x += bump()\nrobot.write(x, 1)", 12),
                            ("a, b = x, bump()\nrobot.write(a * 100 + b, 1)", 111), ("robot.write(s.pop() + len(s), 1)", 6),
                            ("robot.write(1 if bump() > 5 else 2, 1)", 1)):
            with self.subTest(line):
                self.assertEqual(self.written(start + line), [shown])
        for line in ("robot.write(x + (bump() or 1), 1)", "robot.write(len(s) + s.pop(), 1)", "s[bump() - 11] = x",
                     "a, b = x, bump() or 1", "x += bump() or 1", "robot.write(bump() + s.pop(), 1)"):
            with self.subTest(line), self.assertRaisesRegex(ValueError, "Store the value"):
                from_python(start + line)

    def test_functions_in_two_inputs_of_a_step_run_from_left_to_right(self):
        both = "".join(f"def {n}():\n    robot.write('{n}', 9)\n    return {i}\ns = [3, 4]\n"
                       for i, n in enumerate(("former", "latter"), 1))
        for step in ("robot.write(former(), latter())", "robot.beep(former() * 440, latter())",
                     "robot.replace(former(), 's', latter())", "robot.drive(former(), latter(), 'seconds', 20)"):
            with self.subTest(step):
                self.assertEqual(self.written(both + step)[:2], ["former", "latter"])
                file = Lesson(from_python(both + step)).compile()
                self.assertLess(file.index(b"former"), file.index(b"latter"))

    def test_a_search_works_out_its_value_first(self):
        say = "def say():\n    robot.write('spoken', 1)\n    return 'a'\n"
        for line in ("robot.write(say() in s, 2)", "robot.write(s.count(say()), 2)"):
            for start in ("s = []\n", "s = [1]\n"):
                with self.subTest(start + line):
                    self.assertEqual(self.written(say + start + line), ["spoken", 0])
                    self.assertIn(b"spoken", Lesson(from_python(say + start + line)).compile())
        lesson = Lesson(from_python("s = []\nrobot.write(s.index('x'), 1)"))
        self.assertTrue(lesson.compile())
        with self.assertRaisesRegex(ValueError, "not in the list"):
            lesson.simulate()
        with self.assertRaisesRegex(ValueError, "never equals text"):
            Lesson(from_python("s = [1]\nrobot.write(s.index('x'), 1)")).compile()
