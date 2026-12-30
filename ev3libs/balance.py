"""Offline builder for a two-wheel experiment on the standard LEGO EV3 VM."""

from dataclasses import dataclass
from pathlib import Path


def number(name, value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError(f"Choose {name} between {low} and {high}")
    return value


@dataclass(frozen=True)
class BalanceSettings:
    left: str
    right: str
    gyro: int
    diameter_mm: float
    # Power per degree, degree/s, metre and m/s, respectively.
    gains: tuple[float, float, float, float]
    left_sign: int = 1
    right_sign: int = 1
    gyro_sign: int = 1
    arms: str | None = None
    color: int | None = None
    ultrasonic: int | None = None
    infrared: int | None = None

    def __post_init__(self):
        ports = set()
        for role in ("left", "right", "arms", "gyro", "color", "ultrasonic", "infrared"):
            p = getattr(self, role)
            if p is None and role not in ("left", "right", "gyro"):
                continue
            if role in ("left", "right", "arms"):
                if type(p) is not str or p not in tuple("ABCD"):
                    raise ValueError(f"Choose motor A to D for {role}")
            elif type(p) is not int or p not in range(1, 5):
                raise ValueError(f"Choose input 1 to 4 for {role}")
            if p in ports:
                raise ValueError(f"Use a separate port for {role}")
            ports.add(p)
        for sign in (self.left_sign, self.right_sign, self.gyro_sign):
            if type(sign) is not int or sign not in (-1, 1):
                raise ValueError("Each direction must be 1 or -1")
        number("wheel diameter in mm", self.diameter_mm, 35, 70)
        if type(self.gains) is not tuple or len(self.gains) != 4:
            raise ValueError("Give four balance gains")
        for gain, high in zip(self.gains, (30, 3, 2000, 800)):
            number("gain", gain, .001, high)


class BalanceProgram:
    """Record a finite sequence. Only the generated EV3 program drives motors."""

    def __init__(self, settings):
        if not isinstance(settings, BalanceSettings):
            raise ValueError("Choose BalanceSettings for your robot")
        self.settings = settings
        self._steps = []
        self._limit = None
        self._done = False

    def start_balancing(self, seconds=30):
        if self._limit is not None:
            raise ValueError("Start balancing only once")
        self._limit = round(number("time limit in seconds", seconds, 1, 60) * 1000)

    def _active(self):
        if self._limit is None or self._done:
            raise ValueError("Use this between start_balancing and stop_balancing")

    def drive(self, speed, steering=0, *, seconds, arms=0):
        """Centimetres per second. Positive steering turns right."""
        self._active()
        number("speed in cm/s", speed, -10, 10)
        number("steering", steering, -10, 10)
        if type(arms) is not int or not -20 <= arms <= 20 or arms and not self.settings.arms:
            raise ValueError("Choose an arm motor and integer power from -20 to 20")
        self._append("drive", seconds, speed, steering, arms)

    def stand_still(self, seconds):
        self.drive(0, seconds=seconds)

    def follow_colors(self, seconds):
        self._active()
        if not self.settings.color or not self.settings.ultrasonic:
            raise ValueError("Choose a color sensor and an ultrasonic sensor")
        self._append("colors", seconds)

    def remote_control(self, seconds):
        self._active()
        if not self.settings.infrared:
            raise ValueError("Choose an infrared sensor")
        self._append("remote", seconds)

    def _append(self, action, seconds, speed=0, turn=0, arms=0):
        end = self._steps[-1][0] if self._steps else 0
        end += round(1000 * number("seconds", seconds, .1, .5 if arms else 60))
        if end > self._limit or len(self._steps) >= 32:
            raise ValueError("Keep up to 32 actions within the balance time limit")
        self._steps.append((end, action, speed, turn, arms))

    def stop_balancing(self):
        self._active()
        if not self._steps:
            raise ValueError("Choose how long to drive or stand still")
        self._done = True

    def compile(self):
        if not self._done:
            raise ValueError("Finish with stop_balancing()")
        from ._balance_vm import Builder
        return Builder(self.settings, self._steps).image()

    def save(self, path):
        Path(path).write_bytes(self.compile())


def balance_test(settings):
    """Build one gated commissioning image, including the motors-off test."""
    BalanceProgram(settings)
    from ._balance_vm import Builder
    return Builder(settings, ()).image()
