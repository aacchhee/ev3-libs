"""Requirements describe emitted checks and do not alter the program image."""
from unittest import TestCase
from ev3libs import Lesson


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

    def test_named_inputs_are_not_four_devices(self):
        for command, kinds in [("wait_distance(port, '<', 15, 'cm')", (30, 5)),
                              ("write(robot.reflection(port), 1)", (29, 2)),
                              ("reset_angle(port)", (32,)), ("calibrate(port, 'minimum')", (29, 2)),
                              ("write(robot.temperature(port), 1)", (6,)), ("write(robot.color(port), 1)", (29,))]:
            for port in range(1, 5):
                robot = Lesson.from_python(f"port = {port}\nrobot.{command}").robot()
                _, required = robot.compile_with_ports()
                self.assertEqual(required.devices, {str(port): kinds})
                for kind in kinds:
                    self.assertIsNone(required.mismatch({str(port): kind}))
                self.assertEqual(required.mismatch({str(port): 126})["port"], str(port))

    def test_dynamic_choice_retains_on_brick_checks_and_other_fixed_sensors(self):
        program = Lesson.from_python(
            "port = 3\nif robot.pressed(1):\n    port = 4\nrobot.write(robot.reflection(port), 1)")
        _, required = program.robot().compile_with_ports()
        self.assertEqual(required.devices, {"1": (16, 1)})
        for down, expected in [(0, 33), (1, 44)]:
            state = program.simulate(inputs={"touch1": down, "reflection3": 33, "reflection4": 44})
            self.assertIn(str(expected), str(state["display"]))

    def test_initial_wheel_pair_replaces_default(self):
        for setup in ["robot.wheels('A', 'D')", "left = 'A'\nright = 'D'\nrobot.wheels(left, right)"]:
            robot = Lesson.from_python(setup + "\nrobot.start_tank(12,30)\nrobot.wait(0.2)\nrobot.stop_moving()").robot()
            self.assertEqual(set(robot.compile_with_ports()[1].devices), {"A", "D"})
            self.assertEqual(robot.motor_mask, 9)

    def test_motion_before_switch_still_needs_the_default_pair(self):
        robot = Lesson.from_python("robot.start_tank(10,20)\nrobot.wheels('A','D')\nrobot.start_tank(20,10)").robot()
        self.assertEqual(set(robot.compile_with_ports()[1].devices), set("ABCD"))
