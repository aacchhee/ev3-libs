"""The front belongs to the wheel pair, including when two stacks choose it."""

import unittest

from ev3libs import Lesson
from ev3libs.language import render
from tests.test_until import run


class Front(unittest.TestCase):
    def test_movement_in_both_directions(self):
        for ports in ("BC", "CB"):
            for front, sign in (("normal", 1), ("turned", -1)):
                setup = f"robot.wheels('{ports[0]}', '{ports[1]}', '{front}')\n"
                for side in (-1, 1):
                    turn = side * 25
                    speeds = [20, 40] if turn < 0 else [40, 20]
                    for speed in (-40, 40):
                        direction = "forward" if speed > 0 else "backward"
                        left, right = [v * speed // 40 for v in speeds]
                        for step in (
                            f"move('{direction}', 90, 'degrees')",
                            f"steer({turn}, 1, 'rotations')", f"start_steer({turn})",
                            f"drive({turn}, 1, 'seconds', {speed})", f"start_drive({turn}, {speed})",
                            f"tank(90, 'degrees', {left}, {right})", f"start_tank({left}, {right})",
                            f"drive_until(robot.pressed(1), {turn}, {speed})",
                        ):
                            default = 40 if step.startswith("move") else speed
                            source = setup + f"robot.move_speed({default})\nrobot." + step
                            with self.subTest(source=source):
                                lesson = Lesson.from_python(source)
                                lesson.compile()
                                event = lesson.simulate({"touch1": [[0, 0], [1, 1]]})["events"][0]
                                straight = step.startswith("move")
                                wanted = [speed, speed] if straight else [left, right]
                                self.assertEqual(event[2:4], [ports, [sign * v for v in wanted]])
                                ratio = 0 if straight else side * (50 if ports == "BC" else -50)
                                self.assertEqual(run(source, lambda ms: ms >= 100)[0],
                                                 (0, "drive", 6, sign * speed, ratio))

    def test_recorder_and_default_spelling(self):
        for step, reversed_step in (("drive(1, speed=20, turn=-50)", "drive(1, speed=-20, turn=-50)"),
                                    ("steer(-25, 90, 'degrees')", "drive(degrees=90, speed=-50, turn=50)"),
                                    ("tank(1, 'seconds', 20, -15)", "tank(1, 'seconds', -20, 15)")):
            def lesson(front, command):
                return Lesson.from_python(f"robot.wheels('C', 'B'{front})\nrobot.{command}")
            plain = lesson("", step)
            self.assertEqual(render(plain.program[0]["body"][0]), "robot.wheels('C', 'B')")
            self.assertEqual(plain.program, lesson(", 'normal'", step).program)
            turned = lesson(", front='turned'", step)
            self.assertEqual(render(turned.program[0]["body"][0]), "robot.wheels('C', 'B', 'turned')")
            self.assertEqual(turned.compile(), lesson("", reversed_step).compile())
        with self.assertRaises(ValueError):
            Lesson.from_python("robot.wheels('C', 'B', 'wrong')")

    def test_same_ports_new_front(self):
        source = """robot.wheels('B', 'C', 'turned')
robot.start_drive(0, 25)
robot.wheels('B', 'C')
robot.start_drive(0, 25)
robot.stop_moving()"""
        self.assertEqual([e[3] for e in run(source) if e[1] == "drive"], [-25, 25])
        self.assertEqual([e[3] for e in Lesson.from_python(source).simulate()["events"] if e[1] == "move"],
                         [[-25, -25], [25, 25]])

    def test_running_drive_keeps_its_front(self):
        source = """with robot.start():
    robot.wheels('B', 'C', 'turned')
    robot.drive_until(robot.pressed(1), 0, 10 + robot.reflection(3))
    robot.start_drive(0, 25)
with robot.start():
    robot.wait(0.5)
    robot.wheels('B', 'C')"""
        lesson = Lesson.from_python(source)
        lesson.compile()
        events = lesson.simulate({"touch1": [[0, 0], [2, 1]], "reflection3": [[0, 10], [1, 20]]})["events"]
        self.assertEqual([e[3] for e in events if e[1] == "move"], [[-20, -20], [-30, -30], [25, 25]])

    def test_motor_commands_and_readings(self):
        actions = """robot.motor_speed('B', 20)
robot.motor('B', 'clockwise', 1, 'seconds')
robot.reset_degrees('B')
robot.motor_start_at('B', -25)
robot.wait(0.2)
v = robot.speed('B')
a = robot.degrees('B')
robot.motor_until('C', robot.pressed(1), 25)"""
        normal, turned = [Lesson.from_python(f"robot.wheels('B', 'C', '{front}')\n" + actions)
                          for front in ("normal", "turned")]
        self.assertEqual(normal.compile(), turned.compile())
        readings = {"touch1": [[0, 0], [2, 1]]}
        self.assertEqual(normal.simulate(readings), turned.simulate(readings))
