"""NXT light, ultrasonic and temperature sensors behind the same commands as the EV3 sensors."""

from hashlib import sha256
import struct
import unittest

import ev3_dc as ev

from ev3libs import Lesson
from ev3libs.capture import Capture, validate_csv
from ev3libs.native import NativeLesson, whole
from outcomes import Result
from rbf import Program
from robot import Robot, brick_lesson
from ev3libs.testing import simulate
from tests.capture_vm import execute
from tests.test_until import run

NAN = -2**31        # what the firmware gives while a sensor has no data


class Readings(unittest.TestCase):
    def speeds(self, call, kind, raw, port=2):
        """The value of a reading, sent to a motor as its speed."""
        source = f"robot.motor_start_at('A', {call})"
        # A speed of zero is sent as a stop.
        return [x[3] if x[1] == "run" else 0 for x in run(source, sensors={port: (kind, raw)})]

    def test_distance_has_the_same_unit_from_both_sensors(self):
        for cm in (0, 3, 42, 100):
            for unit, size in (("cm", 10), ("mm", 1), ("inches", 25.4)):
                scale = .1 if unit == "mm" else 1
                call = f"robot.distance(2, '{unit}') * {scale}"
                wanted = [whole(cm * 10 / size * scale)]
                with self.subTest(cm=cm, unit=unit):
                    self.assertEqual(self.speeds(call, ev.NXT_ULTRASONIC, lambda ms: cm), wanted)
                    self.assertEqual(self.speeds(call, ev.EV3_ULTRASONIC, lambda ms: cm * 10), wanted)

    def test_no_echo_is_one_number(self):
        call = "robot.distance(2, 'mm') - 2500"
        self.assertEqual(self.speeds(call, ev.NXT_ULTRASONIC, lambda ms: 255), [50])
        self.assertEqual(self.speeds(call, ev.EV3_ULTRASONIC, lambda ms: 2550), [50])

    def test_a_sensor_without_data_is_read_again(self):
        # NaN times ten would overflow to a valid distance.
        for call, kind in (("robot.distance(2, 'cm')", ev.NXT_ULTRASONIC), ("robot.temperature(2)", ev.NXT_TEMPERATURE)):
            raw = 30 if kind == ev.NXT_ULTRASONIC else 30 * 256
            self.assertEqual(self.speeds(call, kind, lambda ms: raw if ms >= 400 else NAN), [30])
        self.assertEqual(self.speeds("robot.reflection(2)", ev.NXT_LIGHT, lambda ms: 30 if ms >= 400 else -128), [30])

    def test_light_uses_percent_and_the_mode_of_the_block(self):
        for name in ("reflection", "ambient"):
            for kind in (ev.EV3_COLOR, ev.NXT_LIGHT):
                for level in (0, 37, 100):
                    with self.subTest(name=name, kind=kind, level=level):
                        self.assertEqual(self.speeds(f"robot.{name}(2)", kind, lambda ms: level), [level])
        for name, mode in (("reflection", 0), ("ambient", 1)):
            image = Lesson.from_python(f"x = robot.{name}(2)\nrobot.wait(x)").robot().compile()
            self.assertIn(ev.opInput_Read + ev.LCX(0) + ev.LCX(1) + ev.LCX(0) + ev.LCX(mode), image)

    def test_temperature_in_degrees_celsius(self):
        for degrees in (-55, -10.5, 0, 21.0625, 85, 127.9375):
            with self.subTest(degrees=degrees):
                call = "robot.temperature(2) / 2 + 0.0625"
                self.assertEqual(self.speeds(call, ev.NXT_TEMPERATURE, lambda ms: int(degrees * 256)),
                                 [whole(degrees / 2 + .0625)])
        source = "robot.motor_start_at('A', (robot.temperature(2) - 21) * 800)"
        # One step of the sensor is a sixteenth of a degree.
        self.assertEqual([x[3] for x in run(source, sensors={2: (ev.NXT_TEMPERATURE, lambda ms: 21 * 256 + 16)})], [50])

    def test_three_temperatures_and_two_distances_at_once(self):
        source = ("a = robot.temperature(1)\nb = robot.temperature(2)\nc = robot.temperature(3)\n"
                  "robot.motor_start_at('A', a)\nrobot.motor_start_at('B', b)\nrobot.motor_start_at('C', c)")
        kinds = {port: (ev.NXT_TEMPERATURE, lambda ms, x=port * 10: x * 256) for port in (1, 2, 3)}
        self.assertEqual([x[3] for x in run(source, sensors=kinds)], [10, 20, 30])
        source = "robot.motor_start_at('A', robot.distance(1, 'cm') + robot.distance(4, 'cm'))"
        kinds = {1: (ev.NXT_ULTRASONIC, lambda ms: 30), 4: (ev.EV3_ULTRASONIC, lambda ms: 250)}
        self.assertEqual([x[3] for x in run(source, sensors=kinds)], [55])

    def test_simulator_gives_the_same_values(self):
        lesson = Lesson.from_python("x = robot.temperature(1)\nwarm = robot.temperature() > 25\ny = robot.temperature(2)\n"
                                    "robot.wait(1)\nz = robot.temperature(1)")
        result = lesson.simulate({"temperature1": [[0, 22.5], [.5, -3.0625]]})
        self.assertEqual(result["variables"], {"x": 22.5, "warm": False, "y": 20, "z": -3.0625})


class Ports(unittest.TestCase):
    def devices(self, source):
        return Lesson.from_python(source).robot().compile_with_ports()[1]

    def test_a_port_accepts_only_sensors_that_can_do_everything_asked_of_it(self):
        light = self.devices("x = robot.reflection(3)\nrobot.wait(x)")
        both = self.devices("x = robot.reflection(3) + robot.color(3)\nrobot.wait(x)")
        for kind in (ev.EV3_COLOR, ev.NXT_LIGHT):
            self.assertIsNone(light.mismatch({"3": kind}))
        self.assertIsNone(both.mismatch({"3": ev.EV3_COLOR}))
        self.assertEqual(both.mismatch({"3": ev.NXT_LIGHT})["port"], "3")
        self.assertEqual(self.devices("x = robot.distance(4)\nrobot.wait(x)").devices,
                         {"4": (ev.EV3_ULTRASONIC, ev.NXT_ULTRASONIC)})
        self.assertEqual(self.devices("x = robot.temperature()\nrobot.wait(x)").devices, {"1": (ev.NXT_TEMPERATURE,)})

    def test_the_ev3_refuses_another_sensor(self):
        for call, kind in (("robot.temperature(2)", ev.NXT_ULTRASONIC), ("robot.distance(2)", ev.NXT_TEMPERATURE),
                           ("robot.color(2)", ev.NXT_LIGHT), ("robot.reflection(2)", ev.NXT_TOUCH)):
            with self.subTest(call):
                self.assertEqual(run(f"robot.motor_start_at('A', {call})", sensors={2: (kind, lambda ms: 10)}), [])


class Recorder(unittest.TestCase):
    def record(self, source, channels, sensors, **settings):
        plan = Capture(channels, 100, 1, **settings)
        files, status, _ = execute(Lesson.from_python(source).robot(capture=plan).compile(), sensors=sensors)
        self.assertEqual(status, Result.DONE)
        text = files[plan.name].decode()
        size, rows = struct.unpack("<ii", files[plan.name[:-4] + ".ok"])
        self.assertEqual(size, len(text))
        self.assertLessEqual(len(text), plan.csv_bytes)
        validate_csv(text, rows)
        return text.splitlines()

    def test_three_temperatures_and_an_nxt_distance(self):
        degrees = (-55, 21.0625, 127.9375)
        kinds = {port: (ev.NXT_TEMPERATURE, lambda ms, x=x: int(x * 256)) for port, x in enumerate(degrees, 1)}
        lines = self.record("robot.wait(0.5)", dict.fromkeys("123", "temperature") | {"4": "distance"},
                            kinds | {4: (ev.NXT_ULTRASONIC, lambda ms: 255)})
        self.assertEqual(lines[0], "elapsed_ms,p1_temperature_C,p2_temperature_C,p3_temperature_C,p4_range_mm")
        self.assertEqual(lines[1], "0,-55.00,21.06,127.94,2550")
        self.assertGreaterEqual(len(lines), 5)

    def test_with_variables_and_marks(self):
        lines = self.record("x = robot.temperature(1)\nrobot.mark(1)\nrobot.wait(0.3)", {"1": "temperature"},
                            {1: (ev.NXT_TEMPERATURE, lambda ms: -8)}, variables=["x"], events=True)
        self.assertEqual(lines[0], "elapsed_ms,event,event_seq,p1_temperature_C,v_x")
        self.assertEqual(lines[1], "0,0,0,-0.03,")
        self.assertTrue(any(line.split(",")[1:] == ["1", "1", "", "-0.03125"] for line in lines), lines)

    def test_download_accepts_only_temperatures_the_sensor_can_have(self):
        head = "elapsed_ms,p1_temperature_C\n0,"
        for good in ("-55.00", "0.00", "127.94"):
            validate_csv(f"{head}{good}\n", 1)
        for bad in ("21", "21.5", "-55.01", "300.00", "nan", "", "1e1"):
            with self.subTest(bad), self.assertRaisesRegex(ValueError, "captureRetry"):
                validate_csv(f"{head}{bad}\n", 1)
        with self.assertRaisesRegex(ValueError, "captureRetry"):
            validate_csv("elapsed_ms,p1_range_mm\n0,21.50\n", 1)


class CheckedRecorder(unittest.TestCase):
    """The compiler for short lessons, with whole numbers."""

    def test_assembly_of_a_distance(self):
        # Generated independently by EV3Basic from tests/reference/Distance.lms.
        p = Program()
        device, mode, busy, distance = p.local(), p.local(), p.local(), p.local(4)
        p.emit(ev.opInput_Device, ev.GET_TYPEMODE, 0, 3, device, mode)
        p.jump(ev.opJr_Eq8, "accepted", device, 30)
        p.jump(ev.opJr_Neq8, "again", device, 5)
        p.label("accepted")
        p.emit(ev.opInput_ReadExt, 0, 3, 0, 0, ev.DATA_RAW, 1, distance)
        p.jump(ev.opJr_Neq8, "again", mode, 0)
        p.emit(ev.opInput_Test, 0, 3, busy)
        p.jump(ev.opJr_True, "again", busy)
        p.jump(ev.opJr_Lt32, "again", distance, 0)
        p.jump(ev.opJr_Gt32, "again", distance, 2550)
        p.jump(ev.opJr_Neq8, "millimeters", device, 5)
        p.emit(ev.opMul32, distance, 10, distance)
        p.label("millimeters")
        p.label("again")
        self.assertEqual(sha256(p.compile()).hexdigest(),
                         "8cf784510e314976c46e65e5b6d330bb636bec35c2a777b674d863a0b9846d74")

    def test_logged_readings(self):
        @brick_lesson
        def read(r):
            near = r.distance_mm(4)
            level = r.reflection(3)
            r.log(near, level)

        for kind, raw in ((ev.EV3_ULTRASONIC, 420), (ev.NXT_ULTRASONIC, 42)):
            for light in (ev.EV3_COLOR, ev.NXT_LIGHT):
                _, status, data = simulate(read(), inputs={4: (kind, [NAN, raw]), 3: (light, [-128, 37])}, settling=[0, 0])
                self.assertEqual(status[-1], Result.DONE)
                self.assertEqual(data.rows[0][1:], (420, 37))
        _, status, _ = simulate(read(), inputs={4: (ev.NXT_LIGHT, [1]), 3: (ev.NXT_LIGHT, [1])})
        self.assertEqual(status[-2:], [4, Result.WRONG_SENSOR])

    def test_studio_program_takes_this_compiler(self):
        lesson = Lesson.from_python("mm = robot.distance(4, 'mm')\nif mm < 200:\n    robot.beep(440, 0.1)")
        robot = lesson.robot()
        self.assertIsInstance(robot, Robot)
        self.assertNotIsInstance(robot, NativeLesson)
        for kind, raw, heard in ((ev.EV3_ULTRASONIC, 190, True), (ev.NXT_ULTRASONIC, 19, True),
                                 (ev.EV3_ULTRASONIC, 210, False), (ev.NXT_ULTRASONIC, 21, False)):
            events, status, _ = simulate(robot, inputs={4: (kind, [raw])})
            self.assertEqual(status[-1], Result.DONE)
            self.assertEqual(any(e[0] == "tone" and e[2] == 440 for e in events), heard)


if __name__ == "__main__":
    unittest.main()
