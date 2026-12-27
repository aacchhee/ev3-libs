"""Autonomous sampling and read-only retrieval for the stock EV3 firmware."""

import re
import struct
from datetime import datetime, timezone

import ev3_dc as ev

from outcomes import Result
from rbf import Program

ROOT = "../prjs/PyRBF"
NAME = re.compile(r"R[0-9]{12}\.csv")
# Stock lms2012.h in KiB. Leave the system reserve plus space for program,
# file allocation, VM objects and stale free-space readings.
TOTAL_KIB = 6000
RESERVE_KIB = 512
# Signed DATA32 is also used for milliseconds and deadline arithmetic.
MAX_MS = 2_000_000_000
SENSOR_COLUMNS = {
    "reflection": ("light_pct",), "ambient": ("ambient_pct",), "color": ("color_id",),
    "rgb": ("red_raw", "green_raw", "blue_raw"), "touch": ("pressed",),
    "distance": ("range_mm",), "angle": ("gyro_deg",), "gyro_rate": ("gyro_dps",),
    "proximity": ("ir_relative",),
}
MOTOR_COLUMNS = {"degrees": ("deg",), "speed": ("speed_pct",), "both": ("deg", "speed_pct")}


def available(brick):
    """Read total and free KiB without changing any device or file."""
    from runner import _send
    p = Program()
    p.emit(ev.opMemory_Usage, ev.GVX(0), ev.GVX(4))
    total, free = struct.unpack("<ii", _send(brick, p, 8))
    return max(0, min(total, free, TOTAL_KIB))


class Capture:
    """One fresh run. Keys are physical sockets, values are measurement modes."""

    def __init__(self, channels, period_ms=50, seconds=60):
        if (type(period_ms) is not int or not 10 <= period_ms <= 60000 or
                type(seconds) is not int or not 1 <= seconds <= MAX_MS // 1000):
            raise ValueError("captureTime")
        if not isinstance(channels, dict) or not channels:
            raise ValueError("captureChannels")
        self.channels = tuple(sorted(channels.items()))
        self.period = period_ms
        self.duration = seconds * 1000
        self.rows = (self.duration + period_ms - 1) // period_ms
        self.name = datetime.now(timezone.utc).strftime("R%y%m%d%H%M%S.csv")
        names = ["elapsed_ms"]
        widths = [4]
        for port, mode in self.channels:
            if not isinstance(port, str) or len(port) != 1 or port not in "ABCD1234":
                raise ValueError("captureChannels")
            columns = MOTOR_COLUMNS if port in "ABCD" else SENSOR_COLUMNS
            if not isinstance(mode, str) or mode not in columns:
                raise ValueError("captureChannels")
            for suffix in columns[mode]:
                names.append(f"{port}_{suffix}" if port in "ABCD" else f"p{port}_{suffix}")
                widths.append(4 if suffix == "deg" else 2)
        self.header = ",".join(names) + "\n"
        self.widths = tuple(widths)
        # Signed decimal maximum width plus a comma or LF for every field.
        self.csv_bytes = len(self.header) + self.rows * sum(12 if w == 4 else 7 for w in widths)
        self.buffer_bytes = self.rows * sum(widths)
        self.required_kib = RESERVE_KIB + (self.buffer_bytes + self.csv_bytes + 1023) // 1024
        if self.required_kib > TOTAL_KIB:
            raise ValueError("captureSpace")

    def preflight(self, brick):
        from runner import wait_idle
        wait_idle(brick, ())
        if available(brick) < self.required_kib:
            raise ValueError("captureSpace")
        files = _files(brick)
        if self.name in files or self.name[:-4] + ".ok" in files:
            raise ValueError("captureExists")


def _files(brick):
    if "PyRBF" not in brick.list_dir("../prjs")[0]:
        return {}
    return {name: size for name, size, _ in brick.list_dir(ROOT)[1]}


def runs(brick):
    from runner import wait_idle
    wait_idle(brick, ())
    files = _files(brick)
    return [dict(name=name, size=size, complete=files.get(name[:-4] + ".ok") == 8 and size > 0)
            for name, size in sorted(files.items(), reverse=True) if NAME.fullmatch(name)]


def _read(brick, name, expected):
    """Bound and verify every upload packet, including the final EOF status."""
    path = f"{ROOT}/{name}".encode("ascii") + b"\0"
    first = brick.send_system_cmd(ev.BEGIN_UPLOAD + struct.pack("<H", 1012) + path)
    if len(first) < 6:
        raise OSError("captureRetry")
    size, handle = struct.unpack_from("<IB", first, 1)
    status, data = first[:1], bytearray(first[6:])
    if size != expected or len(data) != min(size, 1012):
        raise OSError("captureRetry")
    while len(data) < size:
        if status != ev.SYSTEM_REPLY_OK:
            raise OSError("captureRetry")
        count = min(1016, size - len(data))
        part = brick.send_system_cmd(ev.CONTINUE_UPLOAD + struct.pack("<BH", handle, count))
        if len(part) != count + 2 or part[1] != handle:
            raise OSError("captureRetry")
        status = part[:1]
        data.extend(part[2:])
    if status != ev.SYSTEM_END_OF_FILE:
        raise OSError("captureRetry")
    return bytes(data)


def download_csv(brick, name):
    """Return verified ASCII CSV. Leave both the data and completion record intact."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("captureRetry")
    entry = next((r for r in runs(brick) if r["name"] == name and r["complete"]), None)
    if not entry or not 0 < entry["size"] <= TOTAL_KIB * 1024:
        raise ValueError("captureRetry")
    size, rows = struct.unpack("<ii", _read(brick, name[:-4] + ".ok", 8))
    if size != entry["size"] or rows < 1:
        raise OSError("captureRetry")
    data = _read(brick, name, size)
    header, _, body = data.partition(b"\n")
    if (not re.fullmatch(rb"elapsed_ms(?:,(?:[A-D]|p[1-4])_[a-z_]+){1,20}", header)
            or not body.endswith(b"\n") or body.count(b"\n") != rows):
        raise OSError("captureRetry")
    row = re.compile(rb"[0-9]{1,10}(?:,-?[0-9]{1,10}){%d}" % header.count(b","))
    last = -1
    for line in body[:-1].split(b"\n"):
        if not row.fullmatch(line):
            raise OSError("captureRetry")
        stamp = int(line.partition(b",")[0])
        if stamp <= last:
            raise OSError("captureRetry")
        last = stamp
    return data.decode("ascii")


def string(text):
    return b"\x80" + text.encode("ascii") + b"\0"


class Sampler:
    """One VM worker. Only a completed row advances the shared DATA32 counter."""

    def __init__(self, compiler, plan):
        self.plan = plan
        self.columns = [(compiler.share(2), width) for width in plan.widths]
        self.start = compiler.share(4)
        self.count = compiler.share(4)
        self.file = compiler.share(2)
        self.path = string(ROOT + "/" + plan.name)
        self.marker = string(ROOT + "/" + plan.name[:-4] + ".ok")
        self.worker = len(compiler.threads) + 2

    def readings(self, c):
        t = c.t
        for port, mode in self.plan.channels:
            if port in "ABCD":
                c.motor_types(port)
                motor = "ABCD".index(port)
                if mode in ("degrees", "both"):
                    angle = t.take(4)
                    t.emit(ev.opOutput_Get_Count, 0, motor, angle)
                    yield angle
                if mode in ("speed", "both"):
                    speed, out = t.take(1), t.take(4)
                    t.emit(ev.opOutput_Read, 0, motor, speed, t.take(4))
                    t.emit(ev.opMove8_32, speed, out)
                    yield out
            else:
                from .native import SENSORS
                i = int(port) - 1
                if any(p == i and other != mode for p, other in c.facts.modes):
                    raise ValueError("captureConflict")
                c.required.sensor(i, SENSORS[mode])
                yield from c.sample(mode, i)

    def thread(self, c, t):
        c.t, c.step = t, 1
        plan = self.plan
        exists, total, free = t.take(1), t.take(4), t.take(4)
        for path in (self.path, self.marker):
            t.emit(ev.opFilename, ev.EXIST, path, exists)
            t.jump(ev.opJr_True, c.fault(Result.RECORD_EXISTS), exists)
        t.emit(ev.opMemory_Usage, total, free)
        t.jump(ev.opJr_Lt32, c.fault(Result.NO_SPACE), free, plan.required_kib)
        for handle, width in self.columns:
            t.emit(ev.opArray, ev.CREATE16 if width == 2 else ev.CREATE32, plan.rows, handle)
        t.emit(ev.opFile, ev.OPEN_WRITE, self.path, self.file)
        t.emit(ev.opFile, ev.WRITE_TEXT, self.file, ev.DEL_NONE, string(plan.header))
        elapsed, due, narrow = t.take(4), t.take(4), t.take(2)
        t.emit(ev.opMove32_32, 0, due)
        t.label("sample")
        readings = list(self.readings(c))
        # The first valid row precedes every student stack, even after sensor warm-up.
        t.emit(ev.opTimer_Read, elapsed)
        t.jump(ev.opJr_Neq32, "timed", self.count, 0)
        t.emit(ev.opMove32_32, elapsed, self.start)
        t.label("timed")
        t.emit(ev.opSub32, elapsed, self.start, elapsed)
        t.jump(ev.opJr_Gteq32, "over", elapsed, plan.duration)
        for (handle, width), value in zip(self.columns, [elapsed, *readings], strict=True):
            if width == 2:
                t.emit(ev.opMove32_16, value, narrow)
                value = narrow
            t.emit(ev.opArray_Write, handle, self.count, value)
        t.emit(ev.opAdd32, self.count, 1, self.count)
        t.jump(ev.opJr_Gteq32, "over", self.count, plan.rows)
        # Absolute deadlines. A late read skips missed ticks without inventing data.
        t.emit(ev.opDiv32, elapsed, plan.period, due)
        t.emit(ev.opAdd32, due, 1, due)
        t.emit(ev.opMul32, due, plan.period, due)
        t.emit(ev.opSub32, due, elapsed, due)
        t.pause(due)
        t.jump(ev.opJr, "sample")
        c.report(t)
        return t

    def begin(self, c):
        t = c.t
        t.emit(ev.opObject_Start, self.worker)
        t.label("prime")
        t.jump(ev.opJr_True, "fault", c.pending)
        t.jump(ev.opJr_Gt32, "primed", self.count, 0)
        t.pause(1)
        t.jump(ev.opJr, "prime")
        t.label("primed")
        t.emit(ev.opTimer_Read, c.timer)

    def deadline(self, t):
        elapsed = t.take(4)
        t.emit(ev.opTimer_Read, elapsed)
        t.emit(ev.opSub32, elapsed, self.start, elapsed)
        t.jump(ev.opJr_Gteq32, "finish", elapsed, self.plan.duration)

    def finish(self, t):
        """Run after motor stop. One bounded row per write, then a completion record."""
        row, number, small, text = t.take(4), t.take(4), t.take(2), t.take(1, 16)
        capacity = 12 * len(self.columns) + 1
        line, joined = t.take(1, capacity), t.take(1, capacity)
        size, length = t.take(4), t.take(2)
        t.emit(ev.opMove32_32, len(self.plan.header), size)
        t.emit(ev.opMove32_32, 0, row)
        t.label("csv")
        t.emit(ev.opMove8_8, 0, line)
        for i, (handle, width) in enumerate(self.columns):
            t.emit(ev.opArray_Read, handle, row, small if width == 2 else number)
            if width == 2:
                t.emit(ev.opMove16_32, small, number)
            fmt = "%d\n" if i == len(self.columns) - 1 else "%d,"
            t.emit(ev.opStrings, ev.NUMBER_FORMATTED, number, string(fmt), 16, text)
            t.emit(ev.opStrings, ev.ADD, line, text, joined)
            t.emit(ev.opStrings, ev.DUPLICATE, joined, line)
        t.emit(ev.opFile, ev.WRITE_TEXT, self.file, ev.DEL_NONE, line)
        t.emit(ev.opStrings, ev.GET_SIZE, line, length)
        t.emit(ev.opMove16_32, length, number)
        t.emit(ev.opAdd32, size, number, size)
        t.emit(ev.opAdd32, row, 1, row)
        t.jump(ev.opJr_Lt32, "csv", row, self.count)
        t.emit(ev.opFile, ev.CLOSE, self.file)
        t.emit(ev.opFile, ev.OPEN_WRITE, self.marker, self.file)
        t.emit(ev.opFile, ev.WRITE_BYTES, self.file, 4, size)
        t.emit(ev.opFile, ev.WRITE_BYTES, self.file, 4, row)
        t.emit(ev.opFile, ev.CLOSE, self.file)
