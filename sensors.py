"""Percent and raw integer readings on a stock EV3."""

from dataclasses import dataclass, replace

import ev3_dc as ev

from outcomes import Result


@dataclass(frozen=True)
class Sensor:
    type_ids: tuple[int, ...]
    missing: Result
    timeout: Result
    mode: int = 0
    unit: str = "%"
    minimum: int = 0
    maximum: int = 100
    poll_ms: int = 100
    raw_count: int = 0  # zero uses INPUT_READ percent, otherwise READEXT DATA_RAW
    factors: tuple[tuple[int, int], ...] = ()  # (type, factor) for a device with a larger raw unit


TOUCH = Sensor((ev.EV3_TOUCH, ev.NXT_TOUCH), Result.NO_TOUCH, Result.TOUCH_TIMEOUT)
# The NXT light sensor has the same two modes as the color sensor, reflected and ambient light.
# Its raw value is a voltage. INPUT_READ turns it into percent, with the limits in LEGO's table.
REFLECTION = Sensor((ev.EV3_COLOR, ev.NXT_LIGHT), Result.NO_COLOR, Result.LIGHT_TIMEOUT)


def _raw(kind, mode, unit, maximum, minimum=0, count=1):
    return Sensor((kind,), Result.WRONG_SENSOR, Result.INVALID_SAMPLE, mode, unit,
                  minimum, maximum, raw_count=count)


# The NXT ultrasonic sensor counts whole centimeters, and 255 is no echo. Times ten that is
# 2550, the same number as from the EV3 sensor.
DISTANCE = replace(_raw(ev.EV3_ULTRASONIC, 0, "mm", 2550), factors=((ev.NXT_ULTRASONIC, 10),),
                   type_ids=(ev.EV3_ULTRASONIC, ev.NXT_ULTRASONIC))
# 256 steps to a degree Celsius, of which the sensor uses every sixteenth.
TEMPERATURE_STEPS = 256
TEMPERATURE = _raw(ev.NXT_TEMPERATURE, 0, "C/256", 32767, -14080)

# Pin the device type as well as the mode. These ranges describe EV3 UART data.
SOURCES = {
    "pressed": (TOUCH, 1),
    "reflection": (REFLECTION, 3),
    "color": (_raw(ev.EV3_COLOR, 2, "color ID", 7), 3),
    "distance_mm": (DISTANCE, 4),
    "angle": (_raw(ev.EV3_GYRO, 0, "degrees", 32767, -32767), 2),
    "gyro_rate": (_raw(ev.EV3_GYRO, 1, "deg/s", 32767, -32767), 2),
    "proximity": (_raw(ev.EV3_IR, 0, "relative", 100), 4),
    "remote": (_raw(ev.EV3_IR, 2, "button code", 11), 4),
}
BEACON = _raw(ev.EV3_IR, 1, "relative", 100, -25, count=2)
GROUPS = {
    "beacon": (BEACON, 4),
    "rgb": (_raw(ev.EV3_COLOR, 4, "raw", 1023, count=3), 3),
    "remote_channels": (_raw(ev.EV3_IR, 2, "button code", 11, count=4), 4),
}


class PortRequirements:
    """Collect physical sockets at the same sites that emit the EV3 device checks."""

    def __init__(self):
        self.devices = {}
        self.pairs = set()

    def motors(self, ports, same=False):
        for port in ports:
            self.devices[port] = (ev.EV3_LARGE_MOTOR, ev.EV3_MEDIUM_MOTOR)
        if same and len(ports) == 2:
            self.pairs.add(tuple(ports))

    def sensor(self, index, sensor):
        port = str(index + 1)
        previous = self.devices.get(port, sensor.type_ids)
        self.devices[port] = tuple(k for k in previous if k in sensor.type_ids)

    def mismatch(self, actual):
        for port, allowed in self.devices.items():
            if actual[port] not in allowed:
                return dict(port=port, allowed=allowed, found=actual[port])
        for a, b in sorted(self.pairs):
            if actual[a] != actual[b]:
                return dict(port=b, allowed=(actual[a],), found=actual[b])
        return None
