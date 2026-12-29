"""A button on the infrared remote as yes or no, and loops that go on while a condition is true."""

import unittest
from itertools import product

from ev3libs import Lesson
from ev3libs.language import render
from ev3libs.native import INFRARED_MS
from ev3libs.operations import HELD, ROBOT_CALLS, STATE
from tests.test_until import run

# What the infrared sensor reports for every pair of buttons it can tell apart.
CODES = {0: (), 1: ("red up",), 2: ("red down",), 3: ("blue up",), 4: ("blue down",),
         5: ("red up", "blue up"), 6: ("red up", "blue down"), 7: ("red down", "blue up"),
         8: ("red down", "blue down"), 9: ("beacon",), 10: ("red up", "red down"), 11: ("blue up", "blue down")}
BUTTONS = ROBOT_CALLS["remote_is"]["args"]["button"]


class Remote(unittest.TestCase):
    def test_every_code_on_every_channel(self):
        """A button counts as pressed also while another one is held."""
        self.assertEqual(list(HELD), BUTTONS)
        for channel in range(1, 5):
            lines = "\n".join(f"if robot.remote_is({name!r}, {state!r}, 4, {channel}):\n    robot.motor_start_at('A', {i})"
                              for i, (state, name) in enumerate(product(STATE, BUTTONS), 1))
            key = "remote4" if channel == 1 else f"remote_{channel}_4"
            for code, held in CODES.items():
                with self.subTest(channel=channel, code=code):
                    wanted = [i for i, (state, name) in enumerate(product(STATE, BUTTONS), 1) if (name in held) == (state == "pressed")]
                    events = Lesson.from_python(lines).simulate({key: code})["events"]
                    self.assertEqual([e[3][0] for e in events if e[1] == "move"], wanted)
                    codes = [code if i == channel else 0 for i in range(1, 5)]
                    self.assertEqual([s[3] for s in run(lines, remote=lambda ms: codes)], wanted)

    def test_every_code_while_the_sensor_changes_to_the_remote(self):
        """The firmware holds the sensor back for 1.1 s. The first reading has to outlast that."""
        for channel in range(1, 5):
            source = f"while robot.remote(4, {channel}) == 0:\n    robot.wait(0.1)\nrobot.motor_start_at('A', robot.remote(4, {channel}) * 5)"
            for code in range(1, 12):
                with self.subTest(channel=channel, code=code):
                    codes = [code if i == channel else 0 for i in range(1, 5)]
                    sent = run(source, remote=lambda ms: codes, settle=INFRARED_MS)
                    self.assertEqual([s[1:] for s in sent], [("run", 1, code * 5)])
                    self.assertGreaterEqual(sent[0][0], INFRARED_MS)

    def test_state_port_and_channel_may_be_left_out_or_calculated(self):
        for call in ("'blue up'", "'blue up', 'pressed'", "'blue up', 'pressed', 4, 1", "'red up', 'released', p, c", "button='blue up', channel=1"):
            source = f"p = 4\nc = 1\nif robot.remote_is({call}):\n    robot.motor_start_at('A', 9)"
            with self.subTest(call):
                self.assertEqual([s[3] for s in run(source, remote=lambda ms: [7, 0, 0, 0])], [9])
                events = Lesson.from_python(source).simulate({"remote4": 7})["events"]
                self.assertIn("move", [e[1] for e in events])
        self.assertEqual(render(Lesson.from_python("robot.wait_until(robot.remote_is('beacon'))").program[0]["body"][0]),
                         "robot.wait_until(robot.remote_is('beacon', 'pressed', 4, 1))")

    def test_an_unknown_button_or_channel_is_refused(self):
        with self.assertRaises(ValueError):
            Lesson.from_python("x = robot.remote_is('green up')").compile()
        with self.assertRaises(ValueError):
            Lesson.from_python("x = robot.remote_is('red up', 'pressed', 4, 5)").compile()

    def test_drive_with_the_remote_and_stop_when_the_button_is_let_go(self):
        source = "while robot.remote_is('red up'):\n    robot.motor_start_at('A', 30)\nrobot.motor_stop('A')"
        sent = run(source, remote=lambda ms: [5 if ms < 1000 else 3, 0, 0, 0])
        self.assertEqual({s[1:] for s in sent[:-1]}, {("run", 1, 30)})
        self.assertEqual(sent[-1], (1000, "stop", 1))

    def test_events_for_pressed_and_released(self):
        source = "\n\n".join(f"with robot.when(robot.remote_is('red up', {state!r})):\n    robot.motor_start_at('A', {speed})"
                             for state, speed in (("pressed", 40), ("released", 10)))
        events = Lesson.from_python(source).simulate({"remote4": [[0, 0], [1, 1], [2, 0], [3, 5], [4, 3]]}, 5)["events"]
        self.assertEqual([(e[0], e[3][0]) for e in events if e[1] == "move"], [(0, 10), (1, 40), (2, 10), (3, 40), (4, 10)])


class While(unittest.TestCase):
    def test_a_loop_says_while_or_while_not(self):
        for text in ("while robot.pressed(1, 'pressed'):", "while not robot.pressed(1, 'pressed'):",
                     "while (n < 3):", "while not (n < 3):", "while ((n < 3) and (n > 1)):"):
            step = Lesson.from_python(f"n = 0\n{text}\n    n += 1").program[0]["body"][1]
            self.assertEqual(render(step).split("\n")[0], text)

    def test_the_text_of_every_loop_reads_as_the_same_loop(self):
        def step(op, *args, **more):
            return {"op": op, "args": list(args), **more}

        small = step("less", step("variable", "n"), 3)
        for test in (small, step("not", small), step("and", small, step("not", small)), step("not", step("or", small, True)),
                     step("not", step("not", small))):
            loop = step("until", test, body=[step("change", "n", 1)])
            again = Lesson.from_python("n = 0\n" + render(loop)).program[0]["body"][1]
            self.assertEqual(render(again), render(loop))
            self.assertEqual(again["args"], [test])


if __name__ == "__main__":
    unittest.main()
