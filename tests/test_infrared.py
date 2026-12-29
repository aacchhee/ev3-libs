"""The first reading of an infrared sensor has to outlast its change of mode."""

import unittest
from unittest import mock

from ev3libs import Lesson, native

CALLS = {"robot.remote(4, 1)": True, "robot.beacon_heading(4)": True, "robot.beacon_distance(4)": True,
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


if __name__ == "__main__":
    unittest.main()
