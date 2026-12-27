"""Requirements describe emitted checks and do not alter the program image."""
from unittest import TestCase
from ev3_lib import Lesson


class PhysicalPorts(TestCase):
    def test_program_checks_both_wheels(self):
        for duration in (1, 0.5):
            robot = Lesson.from_python(f"robot.move('forward', {duration}, 'seconds')").robot()
            image, required = robot.compile_with_ports()
            self.assertEqual(image, robot.compile())
            self.assertIsNone(required.mismatch({"B":7, "C":7}))
            self.assertIsNotNone(required.mismatch({"B":7, "C":8}))
            self.assertEqual(required.mismatch({"B":126, "C":7})["port"], "B")

    def test_unused_devices_do_not_block_a_lesson(self):
        robot = Lesson.from_python("if robot.pressed(2):\n    robot.beep(440,0.1)").robot()
        _, required = robot.compile_with_ports()
        for touch in (1,16):
            self.assertIsNone(required.mismatch({"2":touch, "A":126}))
        self.assertEqual(required.mismatch({"2":29})["port"], "2")
