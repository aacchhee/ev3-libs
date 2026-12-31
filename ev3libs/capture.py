"""Autonomous sampling and read-only retrieval for the stock EV3 firmware."""

import math
import re
import struct
from datetime import datetime, timezone

import ev3_dc as ev

from outcomes import Result
from rbf import Program
from sensors import TEMPERATURE_STEPS

from .operations import MAX_MARK

ROOT = "../prjs/PyRBF"
NAME = re.compile(r"R[0-9]{12}\.csv")
# Stock lms2012.h in KiB. Leave the system reserve plus space for program,
# file allocation, VM objects and stale free-space readings.
TOTAL_KIB = 6000
RESERVE_KIB = 512
# Signed DATA32 is also used for milliseconds and deadline arithmetic.
MAX_MS = 2_000_000_000
TEMPERATURE_COLUMN = "temperature_C"
SENSOR_COLUMNS = {
    "reflection": ("light_pct",), "ambient": ("ambient_pct",), "color": ("color_id",),
    "rgb": ("red_raw", "green_raw", "blue_raw"), "touch": ("pressed",),
    "distance": ("range_mm",), "angle": ("gyro_deg",), "gyro_rate": ("gyro_dps",),
    "proximity": ("ir_relative",), "temperature": (TEMPERATURE_COLUMN,),
}
MOTOR_COLUMNS = {"degrees": ("deg",), "speed": ("speed_pct",), "both": ("deg", "speed_pct")}


MAX_EVENTS = 1024
MAX_VARIABLES = 8
IDENTIFIER = re.compile(r"[a-zA-Z_][a-zA-Z_0-9]{0,39}")
DECIMAL = re.compile(r"-?[0-9]{1,3}\.[0-9]{2}")  # a temperature, at most as wide as a 16-bit number
NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
# Preserve DATAF bits in a DATA32 array. This quiet NaN can never be a lesson number.
UNASSIGNED = 0x7fc00000
STATE_BYTES = 16  # -1.23456789e-38 followed by comma or LF


def recordable(program, kinds=None):
    """Names and CSV headings of shared scalars in a validated lesson."""
    from .native import Kinds
    shared = getattr(program, "shared", None)
    return {name: "v_" + name for name, kind in (kinds or Kinds(program)).variables.items()
            if kind in ("n", "b") and IDENTIFIER.fullmatch(name)
            and (shared is None or name in shared)}


def _variables(names):
    if (not isinstance(names, (list, tuple)) or len(names) > MAX_VARIABLES
            or any(not isinstance(n, str) or not IDENTIFIER.fullmatch(n) for n in names)
            or len(set(names)) != len(names)):
        raise ValueError("captureVariables")
    return tuple(names)


def available(brick):
    """Read total and free KiB without changing any device or file."""
    from runner import _send
    p = Program()
    p.emit(ev.opMemory_Usage, ev.GVX(0), ev.GVX(4))
    total, free = struct.unpack("<ii", _send(brick, p, 8))
    return max(0, min(total, free, TOTAL_KIB))


class Capture:
    """One fresh run. Keys are physical sockets, values are measurement modes."""

    def __init__(self, channels, period_ms=50, seconds=60, *, variables=(), events=False):
        if (type(period_ms) is not int or not 10 <= period_ms <= 60000 or
                type(seconds) is not int or not 1 <= seconds <= MAX_MS // 1000):
            raise ValueError("captureTime")
        if not isinstance(channels, dict) or not channels:
            raise ValueError("captureChannels")
        if type(events) is not bool:
            raise ValueError("captureChannels")
        self.events = events
        self.variables = _variables(variables)
        if any(not isinstance(port, str) for port in channels):
            raise ValueError("captureChannels")
        self.channels = tuple(sorted(channels.items()))
        self.period = period_ms
        self.duration = seconds * 1000
        self.rows = (self.duration + period_ms - 1) // period_ms
        self.name = datetime.now(timezone.utc).strftime("R%y%m%d%H%M%S.csv")
        names = ["elapsed_ms"]
        if events:
            names.extend(("event", "event_seq"))
        widths = [4]
        self.decimal = set()        # columns that hold a temperature in its raw steps
        for port, mode in self.channels:
            if len(port) != 1 or port not in "ABCD1234":
                raise ValueError("captureChannels")
            columns = MOTOR_COLUMNS if port in "ABCD" else SENSOR_COLUMNS
            if not isinstance(mode, str) or mode not in columns:
                raise ValueError("captureChannels")
            for suffix in columns[mode]:
                names.append(f"{port}_{suffix}" if port in "ABCD" else f"p{port}_{suffix}")
                if suffix == TEMPERATURE_COLUMN:
                    self.decimal.add(len(widths))
                widths.append(4 if suffix == "deg" else 2)
        names.extend("v_" + name for name in self.variables)
        self.header = ",".join(names) + "\n"
        self.widths = tuple(widths)
        # Signed decimal maximum width plus a comma or LF for every field.
        self.row_bytes = sum(12 if w == 4 else 7 for w in widths) + STATE_BYTES * len(self.variables)
        if events:
            self.row_bytes += 4  # 0,0, on samples
        self.csv_bytes = len(self.header) + self.rows * self.row_bytes
        self.buffer_bytes = self.rows * (sum(widths) + 4 * len(self.variables))
        if events:
            # Event time and code are DATA32. Sequence is implicit in the array index.
            event_bytes = 12 * 3 + len(widths) - 1 + STATE_BYTES * len(self.variables)
            self.buffer_bytes += MAX_EVENTS * 4 * (2 + len(self.variables))
            self.csv_bytes += MAX_EVENTS * event_bytes
            self.row_bytes = max(self.row_bytes, event_bytes)
        # Two line buffers, the formatted field and their terminators. Keep
        # the original device budget when recording physical readings alone.
        scratch = 2 * (self.row_bytes + 1) + STATE_BYTES + 1 if events or variables else 0
        self.required_kib = RESERVE_KIB + (self.buffer_bytes + self.csv_bytes + scratch + 1023) // 1024
        if self.required_kib > TOTAL_KIB:
            raise ValueError("captureSpace")

    def check_program(self, image_bytes, vm_bytes, lists):
        """Bound the lesson's share of the reserve before transferring a new image."""
        if not (self.events or self.variables):
            return
        handles = len(self.widths) + len(self.variables) + len(lists) + 1
        if self.events:
            handles += 2 + len(self.variables)
        # Keep half the reserve for the system, VM objects and allocation overhead.
        if handles >= 250 or 2 * image_bytes + vm_bytes + sum(lists) > RESERVE_KIB * 512:
            raise ValueError("captureSpace")

    def settings(self):
        return dict(channels=dict(self.channels), period=self.period, seconds=self.duration // 1000,
                    variables=list(self.variables), events=self.events)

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


def _completion(brick, files, name):
    size = files.get(name, 0)
    marker = name[:-4] + ".ok"
    if not 0 < size <= TOTAL_KIB * 1024 or files.get(marker) != 8:
        return None
    expected, rows = struct.unpack("<ii", _read(brick, marker, 8))
    return rows if expected == size and 0 < rows < size else None


def runs(brick):
    from runner import wait_idle
    wait_idle(brick, ())
    files = _files(brick)
    return [dict(name=name, size=size, complete=_completion(brick, files, name) is not None)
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
    from runner import wait_idle
    wait_idle(brick, ())
    files = _files(brick)
    rows = _completion(brick, files, name)
    if rows is None:
        raise OSError("captureRetry")
    data = _read(brick, name, files[name])
    try:
        text = data.decode("ascii")
        validate_csv(text, rows)
    except ValueError as error:
        raise OSError("captureRetry") from error
    return text


def _channels(names):
    """Require a possible mode per physical socket, in the recorded order."""
    groups = {}
    for name in names:
        port, _, suffix = name.partition("_")
        groups.setdefault(port, []).append(suffix)
    if not groups:
        raise ValueError("captureChannels")
    for port, columns in groups.items():
        modes = (MOTOR_COLUMNS if re.fullmatch("[A-D]", port) else
                 SENSOR_COLUMNS if re.fullmatch("p[1-4]", port) else {})
        if tuple(columns) not in modes.values():
            raise ValueError("captureChannels")


def validate_csv(text, rows):
    """Validate the canonical stock recorder profile, including the completion count."""
    header, _, body = text.partition("\n")
    names = header.split(",")
    if (names[0] != "elapsed_ms" or len(names) != len(set(names))
            or not body.endswith("\n") or body.count("\n") != rows):
        raise ValueError("captureRetry")
    first = next((i for i, name in enumerate(names) if name.startswith("v_")), len(names))
    events = names[1:3] == ["event", "event_seq"]
    start = 3 if events else 1
    _channels(names[start:first])
    _variables([name[2:] if name.startswith("v_") else "" for name in names[first:]])
    assigned = {}
    last, seq = -1, 0
    for line in body[:-1].split("\n"):
        cells = line.split(",")
        if len(cells) != len(names) or not all(re.fullmatch("[0-9]{1,10}", x) for x in cells[:start]):
            raise ValueError("captureRetry")
        stamp = int(cells[0])
        code, index = map(int, cells[1:3]) if events else (0, 0)
        if stamp < last or stamp >= MAX_MS or (last == -1 and (stamp or code)):
            raise ValueError("captureRetry")
        if code:
            seq += 1
            if code > MAX_MARK or seq > MAX_EVENTS or index != seq or any(cells[start:first]):
                raise ValueError("captureRetry")
        else:
            if index or stamp == last:
                raise ValueError("captureRetry")
            for name, cell in zip(names[start:first], cells[start:first], strict=True):
                if name.endswith("_" + TEMPERATURE_COLUMN):
                    if not DECIMAL.fullmatch(cell) or not -55 <= float(cell) <= 128:
                        raise ValueError("captureRetry")
                elif not re.fullmatch("-?[0-9]{1,10}", cell) or not -2**31 <= int(cell) < 2**31:
                    raise ValueError("captureRetry")
        last = stamp
        for i, cell in enumerate(cells[first:]):
            if not cell and assigned.get(i, stamp) == stamp:
                continue
            if not NUMBER.fullmatch(cell) or not math.isfinite(float(cell)):
                raise ValueError("captureRetry")
            assigned.setdefault(i, stamp)


def string(text):
    return b"\x80" + text.encode("ascii") + b"\0"


class Sampler:
    """One VM worker. Only a completed row advances the shared DATA32 counter."""

    def __init__(self, compiler, plan):
        self.plan = plan
        self.columns = [(compiler.share(2), width) for width in plan.widths]
        self.states = [compiler.share(2) for _ in plan.variables]
        self.start = compiler.share(4)
        self.count = compiler.share(4)
        self.file = compiler.share(2)
        self.path = string(ROOT + "/" + plan.name)
        self.marker = string(ROOT + "/" + plan.name[:-4] + ".ok")
        self.worker = len(compiler.stacks) + bool(compiler.hats) + 2
        if plan.events:
            self.emitted = compiler.share(4)
            self.marks = [compiler.share(2) for _ in range(2 + len(self.states))]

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
        for handle in self.states:
            t.emit(ev.opArray, ev.CREATE32, plan.rows, handle)
        if plan.events:
            for handle in self.marks:
                t.emit(ev.opArray, ev.CREATE32, MAX_EVENTS, handle)
        t.emit(ev.opFile, ev.OPEN_WRITE, self.path, self.file)
        t.emit(ev.opFile, ev.WRITE_TEXT, self.file, ev.DEL_NONE, string(plan.header))
        elapsed, due, narrow = t.take(4), t.take(4), t.take(2)
        t.emit(ev.opMove32_32, 0, due)
        t.label("sample")
        readings = list(self.readings(c))
        # The first valid row precedes every student stack, even after sensor warm-up.
        if self.states:
            t.emit(ev.opSleep)
        t.emit(ev.opTimer_Read, elapsed)
        state = self.snapshot(c)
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
        for handle, value in zip(self.states, state, strict=True):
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

    def snapshot(self, c):
        t, values = c.t, []
        for name in self.plan.variables:
            value, done = t.take(4), c.label()
            t.emit(ev.opMove32_32, UNASSIGNED, value)
            t.jump(ev.opJr_False, done, c.assigned[name])
            t.emit(ev.opMove32_32, c.variables[name].code, value)
            t.label(done)
            values.append(value)
        return values

    def mark(self, c, code):
        """One non-yielding append, including timestamp, state and sequence.

        The caller starts a fresh 200-instruction VM timeslice. Even with eight
        variables this section uses fewer than 50 instructions. No sensor, file,
        allocation or waiting operation can suspend the writer. Publish last.
        """
        t, elapsed = c.t, c.t.take(4)
        t.emit(ev.opTimer_Read, elapsed)
        t.emit(ev.opSub32, elapsed, self.start, elapsed)
        t.jump(ev.opJr_Gteq32, "asleep", elapsed, self.plan.duration)
        t.jump(ev.opJr_Gteq32, c.fault(Result.EVENT_FULL), self.emitted, MAX_EVENTS)
        values = [elapsed, code, *self.snapshot(c)]
        for handle, value in zip(self.marks, values, strict=True):
            t.emit(ev.opArray_Write, handle, self.emitted, value)
        t.emit(ev.opAdd32, self.emitted, 1, self.emitted)
        if self.states:
            # Let a simultaneous scan take its snapshot before the next statement.
            t.emit(ev.opSleep)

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
        from .native import real
        degrees = t.take(4) if self.plan.decimal else None
        row, number, small, text = t.take(4), t.take(4), t.take(2), t.take(1, STATE_BYTES + 1)
        capacity = self.plan.row_bytes + 1
        line, joined = t.take(1, capacity), t.take(1, capacity)
        size, length = t.take(4), t.take(2)
        t.emit(ev.opMove32_32, len(self.plan.header), size)
        t.emit(ev.opMove32_32, 0, row)

        def append(value):
            t.emit(ev.opStrings, ev.ADD, line, value, joined)
            t.emit(ev.opStrings, ev.DUPLICATE, joined, line)

        def integer(value, suffix=","):
            t.emit(ev.opStrings, ev.NUMBER_FORMATTED, value, string("%d" + suffix), 16, text)
            append(text)

        def temperature(value, suffix):
            t.emit(ev.opMove32_F, value, degrees)
            t.emit(ev.opDivF, degrees, real(TEMPERATURE_STEPS), degrees)
            t.emit(ev.opStrings, ev.VALUE_FORMATTED, degrees, string("%.2f" + suffix), 16, text)
            append(text)

        def states(handles, index, prefix):
            for i, handle in enumerate(handles):
                suffix = "\n" if i == len(handles) - 1 else ","
                ready = f"{prefix}{i}"
                t.emit(ev.opArray_Read, handle, index, number)
                t.emit(ev.opStrings, ev.DUPLICATE, string(suffix), text)
                t.jump(ev.opJr_Eq32, ready, number, UNASSIGNED)
                t.emit(ev.opStrings, ev.VALUE_FORMATTED, number, string("%.9g" + suffix), STATE_BYTES + 1, text)
                t.label(ready)
                append(text)

        if self.plan.events:
            event, stamp, seq = t.take(4), t.take(4), t.take(4)
            t.emit(ev.opMove32_32, 0, event)
        t.label("csv")
        t.emit(ev.opMove8_8, 0, line)
        if self.plan.events:
            # Merge two monotone streams. An equal sample time always wins.
            t.jump(ev.opJr_Gteq32, "samples", event, self.emitted)
            t.emit(ev.opArray_Read, self.marks[0], event, stamp)
            t.jump(ev.opJr_Gteq32, "event", row, self.count)
            t.emit(ev.opArray_Read, self.columns[0][0], row, number)
            t.jump(ev.opJr_Lteq32, "sample", number, stamp)
            t.label("event")
            integer(stamp)
            t.emit(ev.opArray_Read, self.marks[1], event, number)
            integer(number)
            t.emit(ev.opAdd32, event, 1, seq)
            integer(seq)
            # One empty field per physical reading. No sensor reads at flush.
            append(string("," * (len(self.columns) - 2) + ("," if self.states else "\n")))
            states(self.marks[2:], event, "eventField")
            t.emit(ev.opMove32_32, seq, event)
            t.jump(ev.opJr, "write")
            t.label("samples")
        t.jump(ev.opJr_Gteq32, "close", row, self.count)
        t.label("sample")
        for i, (handle, width) in enumerate(self.columns):
            t.emit(ev.opArray_Read, handle, row, small if width == 2 else number)
            if width == 2:
                t.emit(ev.opMove16_32, small, number)
            write = temperature if i in self.plan.decimal else integer
            write(number, "\n" if not self.states and i == len(self.columns) - 1 else ",")
            if not i and self.plan.events:
                append(string("0,0,"))
        states(self.states, row, "sampleField")
        t.emit(ev.opAdd32, row, 1, row)
        t.label("write")
        t.emit(ev.opFile, ev.WRITE_TEXT, self.file, ev.DEL_NONE, line)
        t.emit(ev.opStrings, ev.GET_SIZE, line, length)
        t.emit(ev.opMove16_32, length, number)
        t.emit(ev.opAdd32, size, number, size)
        t.jump(ev.opJr, "csv")
        t.label("close")
        if self.plan.events:
            t.emit(ev.opAdd32, row, event, row)
        t.emit(ev.opFile, ev.CLOSE, self.file)
        t.emit(ev.opFile, ev.OPEN_WRITE, self.marker, self.file)
        t.emit(ev.opFile, ev.WRITE_BYTES, self.file, 4, size)
        t.emit(ev.opFile, ev.WRITE_BYTES, self.file, 4, row)
        t.emit(ev.opFile, ev.CLOSE, self.file)
