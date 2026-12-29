"""Stock VM instruction layout, recording limits and Bluetooth file replies."""

import struct
from unittest import TestCase

import ev3_dc as ev

from ev3libs import Lesson
from ev3libs.capture import Capture, download_csv, runs
from ev3libs.testing import IDLE, fake_brick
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


class State(TestCase):
    def test_shared_scalars_only(self):
        from ev3libs.capture import recordable

        lesson = Lesson.from_python("""def pause(length):
    local = length * 2
    robot.wait(local)
gain = 0.125
enabled = False
title = 'sensor'
ø = 2
pause(gain)
""")
        self.assertEqual(recordable(lesson.program), {"gain": "v_gain", "enabled": "v_enabled"})
        for names in (["length"], ["local"], ["title"], ["ø"], ["renamed"], ["gain", "gain"],
                      ["gain,"], ["1"], [None], "gain", ["g" + str(i) for i in range(9)]):
            with self.subTest(names=names), self.assertRaisesRegex(ValueError, "captureVariables"):
                lesson.robot(capture=Capture({"A": "speed"}, variables=names))

    def test_all_channels_and_float_precision(self):
        channels = dict.fromkeys("ABCD", "both") | dict.fromkeys("1234", "rgb")
        names = ["x" * 39 + str(i) for i in range(8)]
        plan = Capture(channels, 50, 600, variables=names)
        self.assertEqual(plan.buffer_bytes, (52 + 32) * plan.rows)
        self.assertGreaterEqual(plan.row_bytes, 5 * 12 + 16 * 7 + 8 * len("-1.23456789e-38,"))
        code = "\n".join(f"{name} = 0.25" for name in names)
        image = Lesson.from_python(code).robot(capture=plan).compile()
        self.assertIn(plan.header.encode(), image)
        self.assertIn(ev.opStrings + ev.VALUE_FORMATTED, image)
        self.assertIn(b"%.9g\n", image)
        with self.assertRaisesRegex(ValueError, "captureSpace"):
            Capture(channels, 50, 1200, variables=names)

    def test_transfer_state_and_missingness(self):
        header = b"elapsed_ms,C_speed_pct,v_ratio,v_on\n"
        data = header + b"0,-20,,\n21,0,-0.125,0\n40,4,1e-05,1\n"
        self.assertEqual(download_csv(recorded(data, 3), NAME).encode(), data)
        for bad in (b"40,4,,1", b"40,4,0,", b"40,4,nan,0", b"40,4,1e999,1", b"40,4, 1,0"):
            with self.assertRaises(OSError):
                download_csv(recorded(data.replace(b"40,4,1e-05,1", bad), 3), NAME)
        for key in (b"v_1x", b"v_on", b"v_", b"p4_fake", b"v_foo!"):
            with self.assertRaises(OSError):
                download_csv(recorded(data.replace(b"v_ratio", key), 3), NAME)


class Markers(TestCase):
    def record(self, source, **options):
        from tests.capture_vm import execute
        from outcomes import Result

        plan = Capture({"A": "degrees"}, **options)
        files, status, scans = execute(Lesson.from_python(source).robot(capture=plan).compile())
        self.assertEqual(status, Result.DONE)
        data = bytes(files[plan.name])
        size, rows = struct.unpack("<ii", files[plan.name[:-4] + ".ok"])
        self.assertEqual((size, rows), (len(data), data.count(b"\n") - 1))
        self.assertLessEqual(size, plan.csv_bytes)
        self.assertEqual(download_csv(recorded(data, rows), NAME).encode(), data)
        lines = data.decode().splitlines()
        self.assertEqual(len(scans), sum(1 for line in lines[1:] if not plan.events or line.split(",")[1] == "0"))
        return lines

    def test_timing_and_state(self):
        source = """gain = 0.125
active = False
robot.wait(.012)
robot.mark(7)
robot.reset_timer()
robot.mark(7)
active = True
robot.wait(.037)
robot.mark(8)
gain += 0.5
robot.wait(.007)
robot.mark(9)"""
        self.assertEqual(self.record(source, events=True, variables=["gain", "active"]), [
            "elapsed_ms,event,event_seq,A_deg,v_gain,v_active", "0,0,0,0,,",
            "13,7,1,,0.125,0", "13,7,2,,0.125,0", "50,0,0,-50,0.125,1",
            "50,8,3,,0.125,1", "57,9,4,,0.625,1"])
        self.assertEqual(self.record(source), ["elapsed_ms,A_deg", "0,0", "50,-50"])
        self.assertEqual(self.record("robot.wait(.001)", events=True),
                         ["elapsed_ms,event,event_seq,A_deg", "0,0,0,0"])
        self.assertTrue(Lesson.from_python(source).compile())
        self.assertEqual([e[2] for e in Lesson.from_python(source).simulate()["events"]], [7, 7, 8, 9])

    def test_recorded_start_settings_are_ready_for_parallel_stacks(self):
        source = """with robot.start():
    code = 2
    tempo_bpm = 90
with robot.start():
    robot.mark(code)
    robot.wait(60 / tempo_bpm)
    robot.mark(3)"""
        plain = self.record(source, events=True, period_ms=300, seconds=2)
        tracked = self.record(source, events=True, period_ms=300, seconds=2,
                              variables=["code", "tempo_bpm"])
        self.assertEqual([row.rsplit(",", 2)[0] for row in tracked], plain)
        self.assertEqual(tracked[1], "0,0,0,0,,")
        self.assertEqual(tracked[2], "1,2,1,,2,90")
        self.assertEqual(tracked[-1], "668,3,2,,2,90")

    def test_concurrent_marker_and_snapshot_read_the_same_variable(self):
        rows = self.record("""with robot.start():
    robot.wait(.1)
    x = 1
    robot.mark(x)
with robot.start():
    robot.wait(.1)
    x = 2
    robot.mark(x)""", events=True, variables=["x"])
        marks = [row.split(",") for row in rows[1:] if row.split(",")[1] != "0"]
        self.assertEqual(len(marks), 2)
        for row in marks:
            self.assertEqual(row[1], row[-1])

    def test_recording_calculated_settings_does_not_delay_publication(self):
        source = """with robot.start():
    tempo_bpm = 45 * 2
with robot.start():
    robot.wait(60 / tempo_bpm)
    robot.mark(3)"""
        rows = self.record(source, events=True, period_ms=300, seconds=2, variables=["tempo_bpm"])
        self.assertEqual(rows[-1], "668,3,1,,90")

    def test_parallel_and_scan(self):
        rows = self.record("""with robot.start():
    for _ in range(50):
        robot.mark(11)
with robot.start():
    for _ in range(50):
        robot.mark(12)""", events=True)
        self.assertEqual([int(r.split(",")[2]) for r in rows[2:]], list(range(1, 101)))
        self.assertEqual(sorted(int(r.split(",")[1]) for r in rows[2:]), [11] * 50 + [12] * 50)
        rows = self.record("""for i in range(121):
    angle = 0.25 * i
    robot.mark(i + 1)
    robot.wait(.01)""", events=True, variables=["angle"])
        marks = [line.split(",") for line in rows[1:] if line.split(",")[1] != "0"]
        self.assertEqual([(int(code), int(seq), float(angle)) for _, code, seq, _, angle in marks],
                         [(i + 1, i + 1, i / 4) for i in range(121)])

    def test_overflow_and_missing_motor_leave_no_completion(self):
        from ev3libs.capture import MAX_EVENTS
        from tests.capture_vm import execute
        from outcomes import Result

        plan = Capture({"A": "degrees"}, events=True)
        source = f"for _ in range({MAX_EVENTS + 1}):\n    robot.mark(1)"
        image = Lesson.from_python(source).robot(capture=plan).compile()
        for present, expected in [(True, Result.EVENT_FULL), (False, Result.NO_MOTOR)]:
            files, status, _ = execute(image, motor=present)
            self.assertEqual(status, expected)
            self.assertNotIn(plan.name[:-4] + ".ok", files)
        self.assertEqual(len(self.record(source.replace(str(MAX_EVENTS + 1), str(MAX_EVENTS)),
                                         events=True)), MAX_EVENTS + 2)
        for bad in ("0", "-1", "True", "1.25", "16777216", "'x'"):
            lesson = Lesson.from_python(f"robot.mark({bad})")
            with self.assertRaises(ValueError):
                lesson.compile()
            with self.assertRaises(ValueError):
                lesson.simulate()

    def test_transfer_checks_ties_and_missing_state(self):
        data = b"elapsed_ms,event,event_seq,D_deg,v_x\n0,0,0,0,\n31,0,0,8,2\n31,3,1,,\n33,4,2,,4\n"
        self.assertEqual(download_csv(recorded(data, 4), NAME).encode(), data)
        for bad in (b"30,3,1,,", b"31,3,2,,", b"31,3,1,8,", b"31,0,0,8,", b"31,0,1,8,",
                    b"32,3,1,,", b"31,3,1,,inf"):
            with self.assertRaises(OSError):
                download_csv(recorded(data.replace(b"31,3,1,,", bad), 4), NAME)
        with self.assertRaises(OSError):
            download_csv(recorded(data, 2), NAME)
