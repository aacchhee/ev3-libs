"""Exercise the inspector without opening a connection or running a lesson."""

from contextlib import redirect_stdout
from io import StringIO
import struct
import unittest
from unittest.mock import Mock, patch

import ev3_dc as ev

from ev3libs.testing import INPUTS, INPUT_READS, MOTORS, MOTOR_READS, brick, sensor
from inspect_brick import main, snapshot


class Inspector(unittest.TestCase):
    def test_port_layout_and_read_only_wire_commands(self):
        device = brick(MOTORS, INPUTS)
        output = snapshot(device)
        for fragment in ("Test EV3", "V1.09E", "77%", "B  EV3 Large", "-15%   -420 deg",
                         "D  EV3 Medium", "Released", "NXT Temperature", "22.4 C",
                         "Red", "mode 2 COL-COLOR", "34 cm"):
            self.assertIn(fragment, output)
        self.assertEqual(device.send_direct_cmd.call_count, 2)
        first, second = device.send_direct_cmd.call_args_list
        self.assertEqual(first.args, (MOTOR_READS,))
        self.assertEqual(first.kwargs, dict(local_mem=4, global_mem=32, sync_mode=ev.SYNC))
        self.assertEqual(second.args, (INPUT_READS,))
        self.assertEqual(second.kwargs, dict(local_mem=0, global_mem=128, sync_mode=ev.SYNC))

    def test_invalid_busy_unknown_and_empty(self):
        sensors = (sensor(16, float("nan")) + sensor(29, 60, busy=1) +
                   sensor(45, 4, name=b"custom\nmode", unit=b"mV") + sensor())
        output = snapshot(brick(MOTORS, sensors))
        self.assertEqual(output.count("Waiting for data"), 2)
        self.assertIn("Type 45", output)
        self.assertIn("custom?mode", output)
        self.assertIn("4 mV", output)
        self.assertTrue(output.endswith("4  -"))

    def test_watch_reads_hotplug_and_both_temperature_ports(self):
        updated = (sensor(16, 1) + sensor(6, -1.5, unit=b"c") +
                   sensor(6, 20.5, unit=b"c") + sensor(2, 47, unit=b"pct"))
        device = brick(MOTORS, INPUTS, MOTORS, updated)
        with patch("sys.argv", ["inspect_brick.py", "--usb", "--watch"]), \
                patch("builtins.input", return_value="001122334455"), \
                patch("inspect_brick.ev.EV3") as connection, \
                patch("inspect_brick.socket.setdefaulttimeout"), \
                patch("inspect_brick.time.sleep", side_effect=[None, KeyboardInterrupt]), \
                redirect_stdout(StringIO()) as out:
            connection.return_value.__enter__.return_value = device
            main()
        connection.assert_called_once_with(protocol=ev.USB, host="00:11:22:33:44:55")
        self.assertEqual(device.send_direct_cmd.call_count, 4)
        for item in ("Released", "Pressed", "-1.5 C", "20.5 C", "47 %"):
            self.assertIn(item, out.getvalue())

    def test_short_packet_fails_without_retry(self):
        device = brick(MOTORS, INPUTS[:-1])
        with self.assertRaisesRegex(OSError, "incomplete"):
            snapshot(device)
        self.assertEqual(device.send_direct_cmd.call_count, 2)
