"""Read each input exactly once and guard motion before any command is sent."""

import unittest

from ev3libs import Lesson
from ev3libs.reader import Refusal


class Evaluation(unittest.TestCase):
    def test_no_preparation_outside_a_conditional_move(self):
        function = "def speed():\n    robot.motor_at('D', 1, 'seconds', 20)\n    return 10\n"
        for move in ("motor_until('A', True, speed() or 1)", "drive_until(True, 0, speed() or 1)",
                     "drive_until(True, speed() or 1, 25)", "motor_until('A', robot.pressed(1), speed() or 1)"):
            with self.subTest(move=move), self.assertRaisesRegex(Refusal, "simple value"):
                Lesson.from_python(function + "robot." + move)
        lesson = Lesson.from_python(function + "robot.motor_until('A', True, speed())")
        self.assertFalse(any(e[1] == "move" for e in lesson.simulate()["events"]))
        self.assertTrue(lesson.compile())

    def test_refuse_before_skipping_work_or_faults(self):
        start = "def stop():\n    robot.motor_stop('B')\n    return 2\ns = [1]\nrobot.motor_start_at('B', 20)\n"
        for expr in ("len([stop()])", "1 in range(3, stop())", "1 in [1, s[2]]", "1 in (1, 1/0)",
                     "int(True, stop())", "float(True, base=stop())", "1 in range(2.5)"):
            with self.subTest(expr=expr), self.assertRaises(Refusal):
                Lesson.from_python(start + "x = " + expr + "\nrobot.wait(1)")

    def test_range_needs_an_integral_candidate(self):
        for value in (-1.5, -1, 1, 1.5, 2, 2.5):
            for expr in (str(value), "x"):
                lesson = Lesson.from_python(f"x = {value}\nif {expr} in range(-1, 2):\n    robot.motor_at('B', 1, 'seconds', 10)")
                self.assertEqual(any(e[1] == "move" for e in lesson.simulate()["events"]), value in range(-1, 2))
                self.assertTrue(lesson.compile())

    def test_simple_names_still_work_in_membership_tests(self):
        source = "limit = 3\nrobot.write(2 in range(limit), 1)\nrobot.write(3 in (1, limit), 2)"
        lesson = Lesson.from_python(source)
        self.assertEqual([e[2] for e in lesson.simulate()["events"]], [True, True])
        self.assertTrue(lesson.compile())

    def test_never_assigned_even_on_a_skipped_path(self):
        lesson = Lesson.from_python("if False:\n    robot.write(missing, 1)")
        for run in (lesson.simulate, lesson.compile):
            with self.assertRaisesRegex(ValueError, "assign missing"):
                run()

    def test_boolean_thresholds_are_not_numbers(self):
        for condition in ("light_is(1, '<', True)", "distance_is(4, '<', False, 'cm')", "ambient_is(1, '=', True)"):
            lesson = Lesson.from_python(f"robot.write(robot.{condition}, 1)")
            for run in (lesson.simulate, lesson.compile):
                with self.assertRaisesRegex(ValueError, "number"):
                    run()

    def test_local_scalar_and_outer_list(self):
        lesson = Lesson.from_python("x = [3]\ndef f():\n    x = 7\n    return x\nrobot.write(f(), 1)\nrobot.write(x[0], 2)")
        self.assertEqual([e[2] for e in lesson.simulate()["events"]], [7, 3])
        self.assertTrue(lesson.compile())

    def test_shadowed_builtins_cannot_be_called(self):
        for source in ("max = 4\nx = max(2, 3)", "bool = 4\nx = bool(1)", "int = 7\nx = int(2)",
                       "def f(max):\n    return max(1, 2)\nx = f(4)"):
            with self.assertRaisesRegex(Refusal, "not a function"):
                Lesson.from_python(source)
