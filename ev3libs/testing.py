"""Offline wire and simulator fixtures shared by the EV3 projects."""

import struct
from unittest.mock import Mock

import ev3_dc as ev
import ev3_dc.ev3 as connection

from readings import decode
from recording import LOG_PATH
from vm_trace import trace


IDLE = b"\x40"
RUNNING = b"\x10"
STOPPED = IDLE + bytes(7)
QUIET = IDLE + bytes(3)
ACTIVE = RUNNING + b"\x01\0\0\x49\x01\0\0"
PATH = "../prjs/PyRBF/Lesson.rbf"


def fake_brick(*responses):
    fs = Mock(spec=ev.FileSystem)
    fs.protocol = ev.BLUETOOTH
    fs._physical_ev3 = Mock()
    fs._physical_ev3._socket.gettimeout.return_value = 5
    fs.list_dir.return_value = (("PyRBF",), ())
    fs.read_file.side_effect = lambda path: fs.write_file.call_args.args[1]
    fs.send_direct_cmd.side_effect = responses
    return fs


def run_both(robot, *, mask=0, **hardware):
    image = robot.compile()
    result = bytearray(4)
    events = trace(image, reply=result, mask=mask, **hardware)
    fs = fake_brick(IDLE, QUIET if mask else IDLE, RUNNING, ACTIVE,
                    RUNNING + b"\x01\0\0" + result, STOPPED, QUIET)
    robot.run_live(fs, allow_motion=True)
    fs.write_file.assert_called_once_with(PATH, image, check=False)
    fs.read_file.assert_called_once_with(PATH)
    return events, fs


# Independent direct-command expectations. Type 0, mode -1 (3f) preserve
# the active mode. No program launch, output writes, sensor setup or waits.
MOTOR_READS = bytes.fromhex("""
    99 05 00 10 60 61 a8 00 00 62 40 b3 00 00 64
    99 05 00 11 68 69 a8 00 01 6a 40 b3 00 01 6c
    99 05 00 12 70 71 a8 00 02 72 40 b3 00 02 74
    99 05 00 13 78 79 a8 00 03 7a 40 b3 00 03 7c
""")
INPUT_READS = bytes.fromhex("""
    99050000 60 61 9b0000 62 9d0000003f 64 9915000010 68 9906000008 78
    99050001 e120 e121 9b0001 e122 9d0001003f e124 9915000110 e128 9906000108 e138
    99050002 e140 e141 9b0002 e142 9d0002003f e144 9915000210 e148 9906000208 e158
    99050003 e160 e161 9b0003 e162 9d0003003f e164 9915000310 e168 9906000308 e178
""")


def sensor(kind=126, value=0, mode=0, name=b"", unit=b"", busy=0):
    return struct.pack("<BBBx f16s8s", kind, mode, busy, value, name, unit)


MOTORS = b"".join(struct.pack("<BBbx i", kind, 0, speed, count) for kind, speed, count in
                  [(126, 0, 0), (7, -15, -420), (7, 15, 421), (8, 0, 180)])
INPUTS = (sensor(1, 0, name=b"NXT-TOUCH") + sensor(6, 22.4, name=b"NXT-TEMP-C", unit=b"c") +
          sensor(29, 5, 2, b"COL-COLOR", b"col") + sensor(30, 34, 0, b"US-DIST-CM", b"cm"))


def brick(*replies):
    device = Mock(spec=ev.EV3)
    device.name = "Test EV3"
    device.system.fw_version = "V1.09E"
    device.battery.percentage = 77
    device.send_direct_cmd.side_effect = replies
    return device


def simulate(robot, **kwargs):
    status, files = bytearray(4), {}
    events = trace(robot.compile(), mask=robot.motor_mask, reply=status, files=files,
                   busy_ticks=None, **kwargs)
    return events, list(status), decode(files[LOG_PATH]) if files else None


