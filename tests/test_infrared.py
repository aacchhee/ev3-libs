"""The first reading of an infrared sensor has to outlast its change of mode."""

import unittest
from unittest import mock

from ev3libs import Lesson, native
from ev3libs.language import render
from tests.test_until import run

CALLS = {"robot.remote(4, 1)": True, "robot.beacon_heading(4, 1)": True, "robot.beacon_distance(4, 1)": True,
         "robot.proximity(4)": True, "robot.reflection(3)": False, "robot.distance(4)": False}


class Infrared(unittest.TestCase):
    def test_waits_longer_than_the_firmware_holds_the_sensor_back(self):
        for call, infrared in CALLS.items():
            pauses = []
            pause = native.Thread.pause
            with self.subTest(call), mock.patch.object(
                    native.Thread, "pause", lambda t, ms: (pauses.append(ms), pause(t, ms))[1]):
                native.NativeLesson(Lesson.from_python(f"x = {call}\nrobot.motor_start_at('A', 5)").program).compile()
                waits = {ms * native.SAMPLE_TRIES for ms in pauses if ms in (native.POLL_MS, native.INFRARED_POLL_MS)}
                self.assertEqual(native.INFRARED_POLL_MS in pauses, infrared)
                if infrared:
                    self.assertGreater(max(waits), native.INFRARED_MS + 500)

    def test_beacons_on_all_four_channels(self):
        """The sensor sends direction and distance for channel 1, then 2, 3 and 4. A missing beacon has no distance."""
        none = 0, native.NO_BEACON
        rooms = {"all": [(-25, 0), (-7, 30), (12, 64), (25, 100)], "second and fourth": [none, (9, 40), none, (-3, 5)],
                 "none": [none] * 4}
        for name, seen in rooms.items():
            raw = [x for pair in seen for x in pair]
            inputs = {}
            for i, pair in enumerate(seen, 1):
                if pair != none:
                    place = "4" if i == 1 else f"_{i}_4"
                    inputs["beacon_heading" + place], inputs["beacon_distance" + place] = pair
            for i, pair in enumerate(seen, 1):
                for channel in (str(i), "c"):
                    source = (f"c = {i}\nrobot.motor_start_at('A', robot.beacon_heading(4, {channel}) + 50)\n"
                              f"robot.motor_start_at('B', robot.beacon_distance(4, {channel}) / 2 + 50)")
                    heading, distance = pair if pair != none else (0, -1)
                    # The motors take whole speeds.
                    wanted = [heading + 50, native.whole(distance / 2 + 50)]
                    with self.subTest(room=name, channel=i, by=channel):
                        self.assertEqual([x[3] for x in run(source, remote=lambda ms: raw, settle=native.INFRARED_MS)], wanted)
                        events = Lesson.from_python(source).simulate(inputs)["events"]
                        self.assertEqual([native.whole(e[3][0]) for e in events if e[1] == "move"], wanted)

    def test_beacon_channel_may_be_left_out(self):
        for call in ("robot.beacon_heading()", "robot.beacon_heading(4)", "robot.beacon_heading(channel=1)"):
            step = Lesson.from_python(f"x = {call}\nrobot.wait(1)").program[0]["body"][0]
            self.assertEqual(render(step), "x = robot.beacon_heading(4, 1)")
        for channel in (0, 5):
            with self.assertRaises(ValueError):
                Lesson.from_python(f"x = robot.beacon_distance(4, {channel})\nrobot.wait(1)").compile()


if __name__ == "__main__":
    unittest.main()
