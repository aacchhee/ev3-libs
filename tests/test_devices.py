"""Check the extended input, display and motor contracts with no EV3 present."""

from unittest import TestCase
from unittest.mock import patch

import ev3_dc as ev

from outcomes import Result
from rbf import Program
from readings import decode
from recording import LOG_PATH
from robot import Robot, brick_lesson
from runner import wait_idle
from ev3_lib.testing import simulate
from vm_trace import trace


class Devices(TestCase):
    def test_assembly_fixture(self):
        # Generated independently by EV3Basic from tests/reference/Devices.lms.
        expected = bytes.fromhex(
            "4C45474F5C00000068000100000000001C0000000000000011000000"
            "9E00020004120340444883090250821B01840184110084050102088052656400"
            "3B404C8408010281264C06008400841100AF00012C008296000001A30001000A")
        p = Program()
        red, green, blue, shown, key = p.local(4), p.local(4), p.local(4), p.local(4), p.local()
        p.emit(ev.opInput_ReadExt, 0, 2, 0, 4, ev.DATA_RAW, 3, red, green, blue)
        p.emit(ev.opUI_Button, ev.PRESSED, 2, key)
        p.emit(ev.opUI_Write, ev.LED, 1)
        p.emit(ev.opUI_Draw, ev.CLEAN)
        p.emit(ev.opUI_Draw, ev.SELECT_FONT, 0)
        p.emit(ev.opUI_Draw, ev.TEXT, 1, 2, 8, b"\x80Red\0")
        p.emit(ev.opMove32_F, red, shown)
        p.emit(ev.opUI_Draw, ev.VALUE, 1, 2, 38, shown, 6, 0)
        p.emit(ev.opUI_Draw, ev.UPDATE)
        p.emit(ev.opUI_Draw, ev.SELECT_FONT, 0)
        p.emit(ev.opOutput_Time_Speed, 0, 1, -20, 0, 150, 0, 1)
        p.emit(ev.opOutput_Stop, 0, 1, 0)
        self.assertEqual(p.compile(), expected)

    def test_raw_modes_busy_and_invalid_values_discard_whole_group(self):
        @brick_lesson
        def read(r):
            red, green, blue = r.rgb(3)
            mm = r.distance_mm()
            heading = r.angle()
            r.log(red, green, blue, mm, heading)
            r.show("Check", heading, mm)

        samples = [(99, 99, 99), (98, 98, 98), (11, 1024, 13),
                   (255, -2147483648, 9), (1001, 24, 500)]
        events, status, data = simulate(read(), modes=[0, 4, 4, 4, 4, 0, 0], settling=[1],
                                        inputs={3: (29, samples), 4: (30, [1700]), 2: (32, [-1234])})
        self.assertEqual(status[-1], Result.DONE)
        self.assertEqual(data.rows, ((400, 1001, 24, 500, 1700, -1234),))
        self.assertIn(("show", "Check", 0, -1234, 1700), events)


    def test_invalid_syntax_is_rejected(self):
        @brick_lesson
        def bad_names(r):
            a, a, b = r.rgb()

        @brick_lesson
        def short(r):
            a, b = r.remote_channels()

        @brick_lesson
        def overwrite(r):
            r, g, b = r.rgb()

        @brick_lesson
        def bad_button(r):
            if r.button(6):
                r.stop_all()

        @brick_lesson
        def bad_port(r):
            r.motor("AB", degrees=30)

        @brick_lesson
        def invalid_table(r):
            v = (1, 2, 32768)[r.color()]

        @brick_lesson
        def bad_led(r):
            r.led("violet")

        @brick_lesson
        def bad_text(r):
            r.show("bad\x00string")

        @brick_lesson
        def bad_label(r):
            r.show("Unknown", missing)

        for factory in (bad_names, short, overwrite, bad_button, bad_port, invalid_table, bad_led,
                        bad_text, bad_label):
            with self.subTest(name=factory.__name__), self.assertRaisesRegex(ValueError, "lesson line"):
                factory()

    def test_lookup_bounds_and_missing_remote(self):
        @brick_lesson
        def select(r):
            key = r.remote()
            speed = (10, 20)[key]
            r.drive(0.2, speed=speed)

        for sample, fault in ((2, Result.MATH), (12, Result.INVALID_SAMPLE)):
            events, status, _ = simulate(select(), inputs={4: (33, [sample]*10)})
            self.assertEqual(status[-1], fault)
            self.assertFalse(any(e[0] == "sync" for e in events))
        events, status, _ = simulate(select(), inputs={4: (33, [1])})
        self.assertEqual(status[-1], Result.DONE)
        self.assertIn(("sync", 0, 6, 20, 0, 200, 1), events)

    def test_button_reads_follow_keyword_order(self):
        @brick_lesson
        def steer(r):
            r.show(label="Ready")
            r.led(color="green")
            r.drive(0.2, turn=r.button(1)*50, speed=r.button(2)*20)

        events, status, _ = simulate(steer(), buttons=(1, 2))
        self.assertEqual(status[-1], Result.DONE)
        self.assertIn(("sync", 0, 6, 20, -50, 200, 1), events)


class MotorSafety(TestCase):


    def test_timed_attachment_must_move_even_on_final_poll(self):
        robot = Robot()
        robot.motor("A", seconds=0.1, speed=-25)
        robot.drive(0.1)
        events, status, _ = simulate(robot, counts=lambda i, t: 0)
        self.assertEqual(status[2:], [1, Result.NO_ROTATION])
        self.assertEqual(events[0], ("time", 0, 1, -25, 0, 100, 0, 1))
        self.assertNotIn("sync", [e[0] for e in events])


