"""Stock VM instruction layout, recording limits and Bluetooth file replies."""

import struct
from unittest import TestCase

import ev3_dc as ev

from ev3_lib import Lesson
from ev3_lib.capture import Capture, download_csv, runs
from ev3_lib.testing import IDLE, fake_brick
from rbf import IMAGE, THREAD


class OnBrick(TestCase):
    def test_ten_minutes_wide_and_no_motor_commands_from_sampler(self):
        channels = dict.fromkeys("ABCD", "both") | dict.fromkeys("1234", "rgb")
        plan = Capture(channels, 50, 600)
        self.assertEqual(plan.rows, 12000)
        self.assertEqual(plan.buffer_bytes, 12000 * (4 + 4 * 6 + 12 * 2))
        lesson = Lesson.from_python("while True:\n    robot.wait(1)")
        robot = lesson.robot(capture=plan)
        image, required = robot.compile_with_ports()
        self.assertEqual(robot.motor_mask, 0)
        self.assertEqual(set(required.devices), set(channels))
        self.assertEqual(IMAGE.unpack_from(image)[3], 3)
        offset = THREAD.unpack_from(image, IMAGE.size + 2 * THREAD.size)[0]
        worker = image[offset:]
        self.assertIn(plan.header.encode(), worker)
        self.assertEqual(worker.count(ev.opArray + ev.CREATE16 + ev.LCX(12000)), 16)
        self.assertEqual(worker.count(ev.opArray + ev.CREATE32 + ev.LCX(12000)), 5)
        self.assertNotIn(plan.header.encode(), lesson.compile())

    def test_data32_indices_and_actual_space(self):
        plan = Capture({"1": "touch"}, 10, 600)
        self.assertEqual(plan.rows, 60000)
        self.assertIn(ev.opArray + ev.CREATE16 + ev.LCX(60000),
                      Lesson.from_python("robot.wait(1)").robot(capture=plan).compile())
        for free in (plan.required_kib - 1, plan.required_kib):
            fs = fake_brick(IDLE, struct.pack("<ii", 6000, free))
            if free < plan.required_kib:
                with self.assertRaisesRegex(ValueError, "captureSpace"):
                    plan.preflight(fs)
            else:
                plan.preflight(fs)
            fs.write_file.assert_not_called()
        fs = fake_brick(IDLE, struct.pack("<ii", 6000, 5000))
        fs.list_dir.return_value = (("PyRBF",), ((plan.name, 15, ""),))
        with self.assertRaisesRegex(ValueError, "captureExists"):
            plan.preflight(fs)
        fs.write_file.assert_not_called()

    def test_stop_before_csv_export_and_preserve_motor_requirements(self):
        robot = Lesson.from_python("robot.motor_at('D', 0.1, 'seconds', 20)").robot(
            capture=Capture({"A": "degrees", "2": "distance"}))
        image, required = robot.compile_with_ports()
        self.assertEqual(set(required.devices), set("AD2"))
        self.assertEqual(robot.motor_mask, 8)
        self.assertLess(image.index(ev.opOutput_Stop + ev.LCX(0) + ev.LCX(8)),
                        image.index(ev.opStrings + ev.NUMBER_FORMATTED))
        self.assertIn(b"elapsed_ms,p2_range_mm,A_deg\n", image)

    def test_incompatible_modes_and_invalid_requests(self):
        for bad in ({}, {"P": "speed"}, {"1": "degrees"}, {"C": "angle"}, {"1": "rgb,wrong"}):
            with self.assertRaises(ValueError):
                Capture(bad)
        for interval, seconds in ((1, 60), (10, 0), (True, 1), (10, 2000001), (10, 1000000)):
            with self.assertRaises(ValueError):
                Capture({"1": "angle"}, interval, seconds)
        lesson = Lesson.from_python("light = robot.reflection(3)")
        with self.assertRaisesRegex(ValueError, "captureConflict"):
            lesson.robot(capture=Capture({"3": "rgb"}))
        lesson.robot(capture=Capture({"3": "reflection"}))


NAME = "R260201123456.csv"
OK = NAME[:-4] + ".ok"


def recorded(data, rows, *, truncated=False, marker=True):
    fs = fake_brick(IDLE)
    files = {NAME: data}
    if marker:
        files[OK] = struct.pack("<ii", len(data), rows)
    fs.list_dir.return_value = (("PyRBF",), tuple((k, len(v), "") for k, v in files.items()))
    rest = b""

    def packet(cmd):
        nonlocal rest
        if cmd[:1] == ev.BEGIN_UPLOAD:
            path = cmd[3:-1].decode()
            rest = files[path.split("/")[-1]]
            prefix, count = struct.pack("<IB", len(rest), 5), 1012
        else:
            if cmd[:2] != ev.CONTINUE_UPLOAD + b"\x05":
                raise AssertionError(cmd)
            prefix, count = b"\x05", struct.unpack("<H", cmd[2:])[0]
        chunk, rest = rest[:count], rest[count:]
        if truncated and len(chunk) > 1000:
            chunk = chunk[:-1]
        return (ev.SYSTEM_REPLY_OK if rest else ev.SYSTEM_END_OF_FILE) + prefix + chunk

    fs.send_system_cmd.side_effect = packet
    return fs


class Retrieval(TestCase):
    def test_multi_packet_and_retry(self):
        data = b"elapsed_ms,p3_light_pct,B_deg\n" + b"".join(
            f"{i*50},42,{-4*i}\n".encode() for i in range(12000))
        for bad in (True, False):
            fs = recorded(data, 12000, truncated=bad)
            if bad:
                with self.assertRaisesRegex(OSError, "captureRetry"):
                    download_csv(fs, NAME)
            else:
                self.assertEqual(download_csv(fs, NAME).encode(), data)
                self.assertGreater(fs.send_system_cmd.call_count, 120)
            self.assertEqual(fs.send_direct_cmd.call_count, 1)
            fs.write_file.assert_not_called()

    def test_reject_bad_or_incomplete_data(self):
        fs = recorded(b"", 0, marker=False)
        self.assertFalse(runs(fs)[0]["complete"])
        with self.assertRaises(ValueError):
            download_csv(None, "../Lesson.rbf")
        for data in (b"0,1\n", b"0,-1\n0,2\n", b"0,3\n5,=1\n", b"0,3\n5,6", b"0,3,4\n5,6\n"):
            with self.assertRaises(OSError):
                download_csv(recorded(b"elapsed_ms,A_deg\n" + data, 2), NAME)
