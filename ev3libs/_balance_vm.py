"""Two independent LEGO VM threads. Only thread 1 can energise an output."""

from math import pi

import ev3_dc as ev

from rbf import IMAGE, THREAD, VERSION, Program
from .native import SENSORS, quoted, real as f

PERIOD = 12
LEASE = 40
# Single writer mailbox. The worker publishes its timestamp after the values.
SPEED, TURN, ARM, HEART, BAD, START, STAGE = map(ev.GVX, range(0, 28, 4))
BEAT = ev.GVX(28)


def index(port):
    return ord(port) - ord("A")


def mask(port):
    return 1 << index(port)


class Code(Program):
    def words(self, n):
        return [self.local(4) for _ in range(n)]

    def screen(self, *lines, values=()):
        self.emit(ev.opUI_Draw, ev.CLEAN)
        self.emit(ev.opUI_Draw, ev.SELECT_FONT, 0)
        for row, line in enumerate(lines):
            self.emit(ev.opUI_Draw, ev.TEXT, 1, 2, 12 + 16 * row, quoted(line))
        for col, value in enumerate(values):
            self.emit(ev.opUI_Draw, ev.VALUE, 1, 2 + col * 54, 95, value, 6, 0)
        self.emit(ev.opUI_Draw, ev.UPDATE)

    def confirm(self, name):
        key = self.local()
        for i, state in enumerate((0, 1, 0)):
            label = name + str(i)
            self.label(label)
            self.wait(20)
            self.emit(ev.opUI_Button, ev.PRESSED, 2, key)
            self.jump(ev.opJr_Neq8, label, key, state)

    def cancel(self):
        key = self.local()
        self.emit(ev.opUI_Button, ev.PRESSED, 2, key)
        self.jump(ev.opJr_True, "STOP", key)

    def check_motor(self, port, kind=7):
        device, mode = self.local(), self.local()
        self.emit(ev.opInput_Device, ev.GET_TYPEMODE, 0, 16 + index(port), device, mode)
        self.jump(ev.opJr_Neq8, "MOTOR " + port, device, kind)

    def sensor(self, name, port, *, prime=False, failure="SENSOR"):
        spec = SENSORS[name]
        values = self.words(spec.raw_count)
        device, mode, busy = self.local(), self.local(), self.local()
        self.emit(ev.opInput_Device, ev.GET_TYPEMODE, 0, port - 1, device, mode)
        self.jump(ev.opJr_Neq8, failure, device, spec.type_ids[0])
        self.emit(ev.opInput_ReadExt, 0, port - 1, 0, spec.mode, ev.DATA_RAW, len(values), *values)
        if not prime:
            self.jump(ev.opJr_Neq8, failure, mode, spec.mode)
            self.emit(ev.opInput_Test, 0, port - 1, busy)
            self.jump(ev.opJr_True, failure, busy)
            for value in values:
                self.jump(ev.opJr_Lt32, failure, value, spec.minimum)
                self.jump(ev.opJr_Gt32, failure, value, spec.maximum)
        return values[0]

    def pulse(self, port, power, sample, work):
        # No firmware speed regulator or ramp. Expiry coasts even if the VM hangs.
        # A scheduler pause can straddle a write. Recheck before doing anything
        # else, including writing the second wheel. The kernel lease is separate.
        def deadline():
            self.emit(ev.opTimer_Read, work)
            self.emit(ev.opSub32, work, sample, work)
            self.jump(ev.opJr_Gt32, "LATE", work, 15)
        deadline()
        self.emit(ev.opOutput_Time_Power, 0, mask(port), power, 0, LEASE, 0, 0)
        deadline()


class Builder:
    def __init__(self, settings, steps):
        self.s = settings
        self.trial = not steps
        self.steps = steps or [(2000, "drive", 0, 0, 0), (4300, "drive", 4, 0, 0),
                               (5800, "drive", 2, 5, 0), (12000, "drive", 0, 0, 0)]
        self.wheels = (settings.left, settings.right)
        self.arms = settings.arms if any(step[-1] for step in self.steps) else None
        self.outputs = (*self.wheels, self.arms) if self.arms else self.wheels
        self.all = sum(map(mask, self.outputs))
        actions = {step[1] for step in self.steps}
        self.extra = {}
        if "colors" in actions:
            self.extra.update(color=settings.color, distance=settings.ultrasonic)
        if "remote" in actions:
            self.extra.update(remote=settings.infrared)
        self.t = t = Code()
        self.signs = t.words(2)
        self.pitch_sign, self.bias, self.limit, self.peak, self.mean = t.words(5)
        self.scale = t.local(4)
        self.rows, self.skip = t.words(2)
        self.fields = "stage,ms,dt,raw,left,right,tilt_mdeg,pL,pR,gyroSign,leftSign,rightSign"
        self.columns = [t.local(2) for _ in self.fields.split(",")]

    def worker(self):
        """Read slower inputs and publish targets. Never wait inside feedback."""
        t = Code()
        now, age, gap = t.words(3)
        t.label("scan")
        t.emit(ev.opTimer_Read, now)
        t.emit(ev.opSub32, now, BEAT, gap)
        t.jump(ev.opJr_Gt32, "watchdog", gap, 32)
        t.emit(ev.opSub32, now, START, age)
        samples = {k: t.sensor(k, v) for k, v in self.extra.items()}
        t.emit(ev.opMoveF_F, f(0), SPEED)
        t.emit(ev.opMoveF_F, f(0), TURN)
        t.emit(ev.opMove8_8, 0, ARM)
        if self.trial:
            t.jump(ev.opJr_Neq32, "publish", STAGE, 3)
        for i, (end, action, speed, turn, arm) in enumerate(self.steps):
            after = f"next{i}"
            t.jump(ev.opJr_Gteq32, after, age, end)
            if action == "drive":
                t.emit(ev.opMoveF_F, f(speed / 100), SPEED)
                t.emit(ev.opMoveF_F, f(turn), TURN)
                t.emit(ev.opMove8_8, arm, ARM)
            else:
                if action == "colors":
                    clear = f"clear{i}"
                    t.jump(ev.opJr_Gt32, clear, samples["distance"], 200)
                    t.emit(ev.opMoveF_F, f(-.04), SPEED)
                    t.jump(ev.opJr, "publish")
                    t.label(clear)
                    key = samples["color"]
                    moves = {3: (.05, 0), 2: (.03, -5), 4: (.03, 5)}
                else:
                    key = samples["remote"]
                    moves = {5: (.06, 0), 8: (-.06, 0), 6: (0, 6), 7: (0, -6)}
                for code, (v, steer) in moves.items():
                    label = f"option{i}_{code}"
                    t.jump(ev.opJr_Neq32, label, key, code)
                    t.emit(ev.opMoveF_F, f(v), SPEED)
                    t.emit(ev.opMoveF_F, f(steer), TURN)
                    t.jump(ev.opJr, "publish")
                    t.label(label)
            t.jump(ev.opJr, "publish")
            t.label(after)
        t.label("publish")
        t.emit(ev.opMove32_32, now, HEART)
        t.wait(8)
        t.jump(ev.opJr, "scan")
        t.label("SENSOR")
        t.emit(ev.opMove8_8, 1, BAD)
        t.jump(ev.opJr, "done")
        t.label("watchdog")
        # Deschedule the writer first. It cannot resume or re-arm itself.
        t.emit(ev.opObject_Stop, 1)
        t.emit(ev.opOutput_Stop, 0, self.all, 0)
        t.screen("WATCHDOG", "Motors off", "Support robot")
        t.confirm("leave")
        t.label("done")
        return t

    def counts(self):
        t = self.t
        values = t.words(2)
        for p, value in zip(self.wheels, values):
            t.check_motor(p)
            t.emit(ev.opOutput_Get_Count, 0, index(p), value)
            t.jump(ev.opJr_Lt32, "ENCODER", value, -100000000)
            t.jump(ev.opJr_Gt32, "ENCODER", value, 100000000)
        return values

    def gyro(self):
        return self.t.sensor("gyro_rate", self.s.gyro, failure="GYRO")

    def calibrate(self):
        t = self.t
        start, now, age, total, n, first, change = t.words(7)
        saved = t.words(2)
        t.jump(ev.opJr_Lteq32, "offscreen", STAGE, 0)
        t.screen("Hold upright", "LONG tone: release", "Center stops run")
        t.jump(ev.opJr, "sample")
        t.label("offscreen")
        t.screen("Motors OFF", "Hold upright", "Keep still")
        t.label("sample")
        previous = t.local(4)
        t.emit(ev.opTimer_Read, start)
        t.emit(ev.opMove32_32, start, previous)
        t.jump(ev.opJr, "collect")
        t.label("reset")
        # Once the warning has sounded, motion cancels this launch.
        t.jump(ev.opJr_Gteq32, "MOVING", n, 80)
        t.label("collect")
        t.emit(ev.opMove32_32, 0, total)
        t.emit(ev.opMove32_32, 0, n)
        t.emit(ev.opMove32_32, self.gyro(), first)
        for origin, count in zip(saved, self.counts()):
            t.emit(ev.opMove32_32, count, origin)
        t.label("still")
        t.wait(10)
        t.cancel()
        t.emit(ev.opTimer_Read, now)
        t.emit(ev.opSub32, now, previous, age)
        t.jump(ev.opJr_Gt32, "LATE", age, 35)
        t.emit(ev.opMove32_32, now, previous)
        t.emit(ev.opSub32, now, start, age)
        t.jump(ev.opJr_Gt32, "MOVING", age, 15000)
        raw = self.gyro()
        t.jump(ev.opJr_Lt32, "reset", raw, -5)
        t.jump(ev.opJr_Gt32, "reset", raw, 5)
        t.emit(ev.opSub32, raw, first, change)
        t.jump(ev.opJr_Lt32, "reset", change, -1)
        t.jump(ev.opJr_Gt32, "reset", change, 1)
        for origin, count in zip(saved, self.counts()):
            t.jump(ev.opJr_Neq32, "reset", count, origin)
        t.emit(ev.opAdd32, total, raw, total)
        t.emit(ev.opAdd32, n, 1, n)
        t.jump(ev.opJr_Neq32, "quiet", n, 80)
        t.emit(ev.opSound, ev.TONE, 20, 550, 70)
        t.label("quiet")
        t.jump(ev.opJr_Lt32, "still", n, 140)
        t.emit(ev.opMove32_F, total, self.bias)
        t.emit(ev.opDivF, self.bias, f(140), self.bias)
        t.jump(ev.opJr_Lteq32, "calibrated", STAGE, 0)
        t.emit(ev.opSound, ev.TONE, 20, 880, 65)
        t.emit(ev.opMove32_32, 0, n)
        t.label("before_release")
        t.wait(10)
        t.cancel()
        t.emit(ev.opTimer_Read, now)
        t.emit(ev.opSub32, now, previous, age)
        t.jump(ev.opJr_Gt32, "LATE", age, 35)
        t.emit(ev.opMove32_32, now, previous)
        t.emit(ev.opSub32, self.gyro(), first, change)
        t.jump(ev.opJr_Lt32, "MOVING", change, -1)
        t.jump(ev.opJr_Gt32, "MOVING", change, 1)
        for origin, count in zip(saved, self.counts()):
            t.jump(ev.opJr_Neq32, "MOVING", count, origin)
        t.emit(ev.opAdd32, n, 1, n)
        t.jump(ev.opJr_Lt32, "before_release", n, 12)
        t.label("calibrated")
        self.last_sample = previous

    def directions(self):
        """Measure pitch sign and both encoder signs before allowing power."""
        t = self.t
        last, now, dt, angle, rate, age, began = t.words(7)
        t.emit(ev.opMoveF_F, f(0), angle)
        t.emit(ev.opMove32_32, 1, self.pitch_sign)
        for i, prompt in enumerate(("Lean forward", "Lean back", "Return upright")):
            tag = f"lean{i}"
            t.screen(prompt, "About 10 degrees")
            t.emit(ev.opTimer_Read, began)
            t.emit(ev.opMove32_32, began, last)
            t.label(tag)
            t.wait(10)
            raw = self.gyro()
            t.emit(ev.opTimer_Read, now)
            t.emit(ev.opSub32, now, began, age)
            t.jump(ev.opJr_Gt32, "LEAN", age, 10000)
            t.emit(ev.opSub32, now, last, dt)
            t.jump(ev.opJr_Gt32, "LATE", dt, 35)
            t.emit(ev.opMove32_32, now, last)
            t.emit(ev.opMove32_F, dt, dt)
            t.emit(ev.opMove32_F, raw, rate)
            t.emit(ev.opSubF, rate, self.bias, rate)
            t.emit(ev.opMulF, rate, dt, rate)
            t.emit(ev.opAddF, angle, rate, angle)
            if i == 0:
                t.jump(ev.opJr_GteqF, "positive", angle, f(7000))
                t.jump(ev.opJr_GtF, tag, angle, f(-7000))
                t.emit(ev.opMove32_32, -1, self.pitch_sign)
                t.label("positive")
            else:
                t.emit(ev.opMove32_F, self.pitch_sign, rate)
                t.emit(ev.opMulF, angle, rate, rate)
                if i == 1:
                    t.jump(ev.opJr_GtF, tag, rate, f(-7000))
                else:
                    t.jump(ev.opJr_LtF, tag, rate, f(-1800))
                    t.jump(ev.opJr_GtF, "LEAN", rate, f(2500))
        for i, side in enumerate(("LEFT", "RIGHT")):
            tag = f"hand{i}"
            t.screen("Lift wheels", side + " wheel only", "Roll top forward")
            old = self.counts()
            t.emit(ev.opTimer_Read, began)
            t.label(tag)
            t.wait(15)
            t.emit(ev.opTimer_Read, now)
            t.emit(ev.opSub32, now, began, age)
            t.jump(ev.opJr_Gt32, "ROLL " + side, age, 15000)
            counts = self.counts()
            for j in (1-i, i):
                t.emit(ev.opSub32, counts[j], old[j], dt)
                if j != i:
                    t.jump(ev.opJr_Lt32, "SIDE " + side, dt, -12)
                    t.jump(ev.opJr_Gt32, "SIDE " + side, dt, 12)
            t.emit(ev.opMove32_32, 1, self.signs[i])
            t.jump(ev.opJr_Gteq32, tag+"ok", dt, 35)
            t.jump(ev.opJr_Gt32, tag, dt, -35)
            t.emit(ev.opMove32_32, -1, self.signs[i])
            t.label(tag+"ok")
            t.screen(side + " OK", "Stop wheel")
            t.wait(900)

    def air(self):
        t = self.t
        power, delta, n, last, now = t.words(5)
        for i, side in enumerate(("LEFT", "RIGHT")):
            tag = f"air{i}"
            t.screen("Wheels in air!", "Center: " + side, "brief forward spin")
            t.confirm(tag)
            before = self.counts()
            t.emit(ev.opMul32, self.signs[i], 24, power)
            t.emit(ev.opMove32_32, 0, n)
            t.emit(ev.opTimer_Read, last)
            t.emit(ev.opMove32_32, last, BEAT)
            t.emit(ev.opObject_Start, 2)
            t.label(tag)
            t.cancel()
            raw = self.gyro()
            t.jump(ev.opJr_Lt32, "MOVING", raw, -30)
            t.jump(ev.opJr_Gt32, "MOVING", raw, 30)
            self.counts()
            t.emit(ev.opTimer_Read, now)
            t.emit(ev.opSub32, now, last, delta)
            t.jump(ev.opJr_Gt32, "LATE", delta, 24)
            t.emit(ev.opMove32_32, now, last)
            t.emit(ev.opMove32_32, now, BEAT)
            t.pulse(self.wheels[i], power, now, delta)
            t.wait(12)
            t.cancel()
            t.emit(ev.opAdd32, n, 1, n)
            t.jump(ev.opJr_Lt32, tag, n, 10)
            t.emit(ev.opOutput_Stop, 0, self.all, 0)
            t.emit(ev.opObject_Stop, 2)
            t.emit(ev.opTimer_Read, now)
            t.emit(ev.opSub32, now, last, delta)
            t.jump(ev.opJr_Gt32, "LATE", delta, 24)
            t.wait(200)
            after = self.counts()
            t.emit(ev.opSub32, after[i], before[i], delta)
            t.emit(ev.opMul32, delta, self.signs[i], delta)
            t.jump(ev.opJr_Lt32, "SPIN " + side, delta, 4)
            t.jump(ev.opJr_Gt32, "SPIN " + side, delta, 100)
            t.emit(ev.opSub32, after[1-i], before[1-i], delta)
            t.jump(ev.opJr_Lt32, "SIDE " + side, delta, -4)
            t.jump(ev.opJr_Gt32, "SIDE " + side, delta, 4)
            t.screen(side + " forward?", "Yes: center", "No: Back to quit")
            t.confirm(tag+"yes")

    def log(self, age, dt, raw, counts, tilt, powers):
        t = self.t
        t.jump(ev.opJr_Gteq32, "logged", self.rows, 1200)
        t.emit(ev.opSub32, self.skip, 1, self.skip)
        t.jump(ev.opJr_Gt32, "logged", self.skip, 0)
        t.emit(ev.opMove32_32, 5, self.skip)
        angle = t.local(4)
        t.emit(ev.opMulF, tilt, f(1000), angle)
        t.emit(ev.opMoveF_32, angle, angle)
        fields = (STAGE, age, dt, raw, *counts, angle, *powers, self.pitch_sign, *self.signs)
        for handle, value in zip(self.columns, fields, strict=True):
            t.emit(ev.opArray_Write, handle, self.rows, value)
        t.emit(ev.opAdd32, self.rows, 1, self.rows)
        t.label("logged")

    def flush(self):
        t = self.t
        handle, row, value = t.local(2), t.local(4), t.local(4)
        line, joined, text = t.local(count=192), t.local(count=192), t.local(count=16)
        t.jump(ev.opJr_Eq32, "written", self.rows, 0)
        t.emit(ev.opFile, ev.OPEN_WRITE, quoted("Run.csv"), handle)
        t.jump(ev.opJr_Lt16, "written", handle, 0)
        t.emit(ev.opFile, ev.WRITE_TEXT, handle, ev.DEL_NONE, quoted(self.fields + "\n"))
        t.emit(ev.opMove32_32, 0, row)
        t.label("write")
        t.emit(ev.opStrings, ev.DUPLICATE, quoted(""), line)
        for i, column in enumerate(self.columns):
            t.emit(ev.opArray_Read, column, row, value)
            fmt = "%d\n" if i == len(self.columns)-1 else "%d,"
            t.emit(ev.opStrings, ev.NUMBER_FORMATTED, value, quoted(fmt), 16, text)
            t.emit(ev.opStrings, ev.ADD, line, text, joined)
            t.emit(ev.opStrings, ev.DUPLICATE, joined, line)
        t.emit(ev.opFile, ev.WRITE_TEXT, handle, ev.DEL_NONE, line)
        t.emit(ev.opAdd32, row, 1, row)
        t.jump(ev.opJr_Lt32, "write", row, self.rows)
        t.emit(ev.opFile, ev.CLOSE, handle)
        t.label("written")

    def feedback(self):
        t = self.t
        now, last, age, dt, seconds, n, late, tmp, key = t.words(9)
        tilt, rate, speed, error, base, step, want, stale, old_raw = t.words(9)
        powers, stalls, quiet = t.words(2), t.words(2), t.words(2)
        turn_ms, differential, still_ms = t.words(3)
        previous = self.counts()
        if self.arms:
            arm_count, arm_last, arm_quiet = t.words(3)
            t.emit(ev.opOutput_Get_Count, 0, index(self.arms), arm_last)
            t.emit(ev.opMove32_32, 0, arm_quiet)
        for x in (n, late, self.peak, self.skip, stale, turn_ms, differential, still_ms, *stalls, *quiet, *powers):
            t.emit(ev.opMove32_32, 0, x)
        for x in (tilt, speed, error):
            t.emit(ev.opMoveF_F, f(0), x)
        t.emit(ev.opMove32_32, self.gyro(), old_raw)
        t.jump(ev.opJr_Eq32, "run", STAGE, 0)
        t.emit(ev.opUI_Button, ev.PRESSED, 2, key)
        t.jump(ev.opJr_True, "STOP", key)
        t.emit(ev.opTimer_Read, tmp)
        t.emit(ev.opSub32, tmp, self.last_sample, tmp)
        t.jump(ev.opJr_Gt32, "LATE", tmp, 35)
        t.emit(ev.opSound, ev.TONE, 25, 1320, 280)
        t.label("run")
        t.emit(ev.opTimer_Read, START)
        t.emit(ev.opMove32_32, START, last)
        t.wait(PERIOD)
        t.label("tick")
        t.emit(ev.opTimer_Read, now)
        t.emit(ev.opSub32, now, last, dt)
        t.emit(ev.opMove32_32, now, last)
        t.emit(ev.opSub32, now, START, age)
        t.jump(ev.opJr_Lt32, "LATE", dt, 1)
        t.jump(ev.opJr_Gt32, "LATE", dt, 30)
        t.emit(ev.opMove32_32, now, BEAT)
        t.jump(ev.opJr_Lteq32, "peak", dt, self.peak)
        t.emit(ev.opMove32_32, dt, self.peak)
        t.label("peak")
        t.jump(ev.opJr_Lteq32, "ontime", dt, 18)
        t.emit(ev.opAdd32, late, 1, late)
        t.jump(ev.opJr_Gteq32, "LATE", late, 3)
        t.jump(ev.opJr, "check")
        t.label("ontime")
        t.emit(ev.opMove32_32, 0, late)
        t.label("check")
        t.emit(ev.opUI_Button, ev.PRESSED, 2, key)
        t.jump(ev.opJr_True, "STOP", key)
        t.jump(ev.opJr_True, "SENSOR", BAD)
        t.emit(ev.opSub32, now, HEART, tmp)
        t.jump(ev.opJr_Gt32, "WORKER", tmp, 80)
        t.jump(ev.opJr_Gteq32, "complete", age, self.limit)
        t.emit(ev.opAdd32, n, 1, n)
        raw = self.gyro()
        counts = self.counts()
        t.emit(ev.opAdd32, stale, dt, stale)
        t.jump(ev.opJr_Eq32, "same", raw, old_raw)
        t.emit(ev.opMove32_32, 0, stale)
        t.label("same")
        t.emit(ev.opMove32_32, raw, old_raw)
        t.jump(ev.opJr_Eq32, "dry", STAGE, 0)
        t.jump(ev.opJr_Gt32, "FROZEN", stale, 250)
        t.label("dry")
        t.emit(ev.opMove32_F, dt, seconds)
        t.emit(ev.opMulF, seconds, f(.001), seconds)
        t.emit(ev.opMove32_F, raw, rate)
        t.emit(ev.opSubF, rate, self.bias, rate)
        t.emit(ev.opMove32_F, self.pitch_sign, tmp)
        t.emit(ev.opMulF, rate, tmp, rate)
        t.emit(ev.opMath, ev.ABS, rate, tmp)
        t.jump(ev.opJr_GtF, "FALL", tmp, f(220))
        # Leaky rate integral suppresses slow bias changes. Angles in degrees.
        t.emit(ev.opMulF, tilt, f(.30), tmp)
        t.emit(ev.opSubF, rate, tmp, tmp)
        t.emit(ev.opMulF, tmp, seconds, tmp)
        t.emit(ev.opAddF, tilt, tmp, tilt)
        t.emit(ev.opMath, ev.ABS, tilt, tmp)
        t.jump(ev.opJr_GtF, "FALL", tmp, f(20))

        t.emit(ev.opMove32_32, 0, step)
        for i, (count, old, sign) in enumerate(zip(counts, previous, self.signs)):
            ok, moving = f"ok{i}", f"moving{i}"
            t.emit(ev.opSub32, count, old, tmp)
            t.emit(ev.opMove32_32, count, old)
            t.jump(ev.opJr_Lt32, "ENCODER", tmp, -45)
            t.jump(ev.opJr_Gt32, "ENCODER", tmp, 45)
            t.emit(ev.opMul32, tmp, sign, tmp)
            t.emit(ev.opAdd32, step, tmp, step)
            t.emit(ev.opAdd32 if i == 0 else ev.opSub32, differential, tmp, differential)
            t.jump(ev.opJr_Neq32, moving, tmp, 0)
            t.jump(ev.opJr_Eq32, moving, STAGE, 0)
            t.jump(ev.opJr_Gteq32, ok+"load", powers[i], 8)
            t.jump(ev.opJr_Gt32, moving, powers[i], -8)
            t.label(ok+"load")
            t.emit(ev.opAdd32, quiet[i], dt, quiet[i])
            t.jump(ev.opJr_Gt32, "STALL", quiet[i], 140)
            t.jump(ev.opJr, ok)
            t.label(moving)
            t.emit(ev.opMove32_32, 0, quiet[i])
            t.label(ok)
        # Small steering commands can remain below either wheel's stall
        # threshold. Require independent evidence of differential rotation.
        t.emit(ev.opMath, ev.ABS, TURN, tmp)
        t.jump(ev.opJr_EqF, "turn_reset", tmp, f(0))
        t.emit(ev.opAdd32, turn_ms, dt, turn_ms)
        t.jump(ev.opJr_Lt32, "turn_done", turn_ms, 400)
        t.jump(ev.opJr_Gteq32, "turn_reset", differential, 2)
        t.jump(ev.opJr_Gt32, "STALL", differential, -2)
        t.label("turn_reset")
        t.emit(ev.opMove32_32, 0, turn_ms)
        t.emit(ev.opMove32_32, 0, differential)
        t.label("turn_done")
        t.jump(ev.opJr_EqF, "drive_reset", SPEED, f(0))
        t.jump(ev.opJr_Neq32, "drive_reset", step, 0)
        t.emit(ev.opAdd32, still_ms, dt, still_ms)
        t.jump(ev.opJr_Gt32, "STALL", still_ms, 400)
        t.jump(ev.opJr, "drive_done")
        t.label("drive_reset")
        t.emit(ev.opMove32_32, 0, still_ms)
        t.label("drive_done")
        # World wheel rotation = mean relative encoder rotation + body pitch.
        t.emit(ev.opMove32_F, step, step)
        t.emit(ev.opMulF, step, f(.5), step)
        t.emit(ev.opMulF, rate, seconds, tmp)
        t.emit(ev.opAddF, step, tmp, step)
        t.emit(ev.opMulF, step, f(pi*self.s.diameter_mm/360000), step)
        t.emit(ev.opMoveF_F, SPEED, want)
        t.emit(ev.opMulF, want, seconds, tmp)
        t.emit(ev.opSubF, step, tmp, tmp)
        t.emit(ev.opAddF, error, tmp, error)
        t.emit(ev.opMath, ev.ABS, error, tmp)
        t.jump(ev.opJr_GtF, "TRAVEL", tmp, f(.28))
        # Filter the measured velocity using its actual sample interval.
        t.emit(ev.opMulF, speed, f(.025), tmp)
        t.emit(ev.opAddF, step, tmp, step)
        t.emit(ev.opAddF, seconds, f(.025), tmp)
        t.emit(ev.opDivF, step, tmp, speed)
        t.emit(ev.opMoveF_F, f(0), base)
        for gain, x in zip(self.s.gains, (tilt, rate, error, speed)):
            t.emit(ev.opMulF, x, f(gain), tmp)
            t.emit(ev.opAddF, base, tmp, base)
        # Small reverse transient initiates a lean towards the requested speed.
        t.emit(ev.opMulF, want, f(45), tmp)
        t.emit(ev.opSubF, base, tmp, base)
        t.emit(ev.opMulF, base, self.scale, base)
        for i, (power, sign, stall) in enumerate(zip(powers, self.signs, stalls)):
            clipped, below, clear = f"clip{i}", f"below{i}", f"clear{i}"
            t.emit(ev.opAddF if i == 0 else ev.opSubF, base, TURN, tmp)
            t.emit(ev.opMoveF_32, tmp, power)
            t.jump(ev.opJr_Lt32, below, power, 100)
            t.emit(ev.opMove32_32, 100, power)
            t.jump(ev.opJr, clipped)
            t.label(below)
            t.jump(ev.opJr_Gt32, clear, power, -100)
            t.emit(ev.opMove32_32, -100, power)
            t.label(clipped)
            t.emit(ev.opAdd32, stall, dt, stall)
            t.jump(ev.opJr_Gteq32, "FULL", stall, 180)
            t.jump(ev.opJr, clear+"ed")
            t.label(clear)
            t.emit(ev.opMove32_32, 0, stall)
            t.label(clear+"ed")
            t.emit(ev.opMul32, power, sign, power)

        if self.arms:
            t.check_motor(self.arms, 8)
            t.emit(ev.opOutput_Get_Count, 0, index(self.arms), arm_count)
            t.jump(ev.opJr_Eq8, "arm_idle", ARM, 0)
            t.jump(ev.opJr_Neq32, "arm_idle", arm_count, arm_last)
            t.emit(ev.opAdd32, arm_quiet, dt, arm_quiet)
            t.jump(ev.opJr_Gt32, "STALL", arm_quiet, 150)
            t.jump(ev.opJr, "arm_done")
            t.label("arm_idle")
            t.emit(ev.opMove32_32, 0, arm_quiet)
            t.label("arm_done")
            t.emit(ev.opMove32_32, arm_count, arm_last)
        t.jump(ev.opJr_Eq32, "passive", STAGE, 0)
        for port, power in zip(self.outputs, (*powers, ARM)):
            t.pulse(port, power, now, tmp)
        t.label("passive")
        if self.trial:
            self.log(age, dt, raw, counts, tilt, powers)
        t.emit(ev.opTimer_Read, tmp)
        t.emit(ev.opSub32, tmp, now, tmp)
        t.jump(ev.opJr_Gteq32, "tick", tmp, PERIOD)
        t.emit(ev.opSub32, PERIOD, tmp, tmp)
        t.emit(ev.opTimer_Wait, tmp, t.timer_local())
        t.emit(ev.opTimer_Ready, t.timer_local())
        t.jump(ev.opJr, "tick")
        t.label("complete")
        t.emit(ev.opOutput_Stop, 0, self.all, 0)
        t.emit(ev.opMove32_F, age, age)
        t.emit(ev.opAdd32, n, 1, n)
        t.emit(ev.opMove32_F, n, n)
        t.emit(ev.opDivF, age, n, self.mean)
        t.emit(ev.opMove32_F, self.peak, self.peak)

    def image(self):
        t = self.t
        t.emit(ev.opOutput_Stop, 0, self.all, 0)
        t.emit(ev.opMove32_32, 0, self.rows)
        if self.trial:
            for column in self.columns:
                t.emit(ev.opArray, ev.CREATE32, 1200, column)
            t.screen("Motors OFF", "Hold upright", "Center to check")
            t.confirm("initial")
            t.emit(ev.opMove32_32, -1, STAGE)
        else:
            t.screen("Support upright", "Center to start")
            t.confirm("initial")
            t.emit(ev.opMove32_32, 1, STAGE)
            t.emit(ev.opMove32_32, self.steps[-1][0], self.limit)
            for dst, value in zip((*self.signs, self.pitch_sign),
                                  (self.s.left_sign, self.s.right_sign, self.s.gyro_sign)):
                t.emit(ev.opMove32_32, value, dst)
        t.sensor("gyro_rate", self.s.gyro, prime=True, failure="GYRO")
        for name, port in self.extra.items():
            t.sensor(name, port, prime=True)
        settle = t.local(4)
        t.emit(ev.opMove32_32, 100, settle)
        t.label("settle")
        t.wait(10)
        t.cancel()
        t.emit(ev.opSub32, settle, 1, settle)
        t.jump(ev.opJr_Gt32, "settle", settle, 0)
        t.label("prepare")
        self.calibrate()
        if self.trial:
            t.jump(ev.opJr_Gteq32, "ready", STAGE, 0)
            self.directions()
            t.screen("Timing: motors OFF", "Hold still upright", "Center to measure")
            t.confirm("time")
            t.emit(ev.opMove32_32, 0, STAGE)
            t.emit(ev.opMove32_32, 2000, self.limit)
            t.jump(ev.opJr, "prepare")
        t.label("ready")
        t.emit(ev.opUI_Read, ev.GET_VBATT, self.scale)
        t.jump(ev.opJr_Nan, "BATTERY", self.scale)
        t.jump(ev.opJr_LtF, "BATTERY", self.scale, f(6.2))
        t.jump(ev.opJr_GtF, "BATTERY", self.scale, f(10))
        t.emit(ev.opDivF, f(8), self.scale, self.scale)
        for name, port in self.extra.items():
            t.sensor(name, port)
        if self.arms:
            t.check_motor(self.arms, 8)
        t.emit(ev.opTimer_Read, START)
        t.emit(ev.opMove32_32, START, HEART)
        t.emit(ev.opMove32_32, START, BEAT)
        t.emit(ev.opObject_Start, 2)
        self.feedback()
        t.emit(ev.opObject_Stop, 2)
        if self.trial:
            t.screen("Motors off", "Support robot", "Saving data")
            t.jump(ev.opJr, "save")
            t.label("result")
            t.jump(ev.opJr_Neq32, "powered", STAGE, 0)
            t.jump(ev.opJr_GtF, "SLOW", self.mean, f(15))
            t.jump(ev.opJr_GtF, "SLOW", self.peak, f(22))
            t.screen("TIME OK", "Mean / max ms", "Center for signs", values=(self.mean, self.peak))
            t.confirm("timed")
            signs = t.words(3)
            for x, y in zip((self.pitch_sign, *self.signs), signs):
                t.emit(ev.opMove32_F, x, y)
            t.screen("Gyro / left / right", "Record signs", "Lift wheels", "Center to continue", values=signs)
            t.confirm("signs")
            self.air()
            for stage, prompt, duration in [(1, "Test 10 s", 10000), (2, "Test 30 s", 30000),
                                            (3, "Drive + turn 12 s", 12000),
                                            (4, "Light push 8 s", 8000)]:
                t.label(f"stage{stage}")
                t.screen("Previous OK?", prompt, "On mat, hold ready", "Yes: center", "No: Back")
                t.confirm(f"nextstage{stage}")
                t.emit(ev.opMove32_32, stage, STAGE)
                t.emit(ev.opMove32_32, duration, self.limit)
                t.jump(ev.opJr, "prepare")
            t.label("powered")
            t.jump(ev.opJr_Eq32, "stage2", STAGE, 1)
            t.jump(ev.opJr_Eq32, "stage3", STAGE, 2)
            t.jump(ev.opJr_Eq32, "stage4", STAGE, 3)
        t.jump(ev.opJr, "OK")
        faults = ["BATTERY", "GYRO", "SENSOR", "ENCODER", "MOVING", "LATE", "FALL", "STALL", "FULL",
                  "WORKER", "FROZEN", "TRAVEL", "STOP", "OK"]
        faults += ["MOTOR " + port for port in self.outputs]
        if self.trial:
            faults += ["LEAN", "SLOW"] + [what+" "+side for what in ("SIDE", "ROLL", "SPIN")
                                           for side in ("LEFT", "RIGHT")]
        for reason in faults:
            t.label(reason)
            t.emit(ev.opOutput_Stop, 0, self.all, 0)
            t.emit(ev.opObject_Stop, 2)
            t.screen(reason, "Motors off", "Mean / max ms" if reason == "SLOW" else "Support robot",
                     values=(self.mean, self.peak) if reason == "SLOW" else ())
            if self.trial:
                t.emit(ev.opMove32_32, -2, STAGE)
            t.jump(ev.opJr, "save")
        t.label("save")
        if self.trial:
            self.flush()
            t.jump(ev.opJr_Gteq32, "result", STAGE, 0)
        t.label("end")
        t.confirm("exit")
        heads = bodies = b""
        for thread in (t, self.worker()):
            code, size = thread.instructions()
            heads += THREAD.pack(IMAGE.size + 2 * THREAD.size + len(bodies), 0, 0, (size+3)//4*4)
            bodies += code + ev.opObject_End
        return IMAGE.pack(b"LEGO", IMAGE.size+len(heads)+len(bodies), VERSION, 2, 32) + heads + bodies
