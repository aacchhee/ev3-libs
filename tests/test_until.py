"""Moves that hold their own stop condition, in the simulator and in the EV3 instructions."""

import math
import operator
import struct
import unittest

import ev3_dc as ev

from ev3libs import Lesson
from ev3libs.native import NativeLesson
from rbf import IMAGE, THREAD

TOUCH, COLOR, INFRARED, LARGE_MOTOR = 16, 29, 33, 7
MOVES = {ev.opMove8_8: "bb", ev.opMove8_32: "bi", ev.opMove16_16: "hh", ev.opMove32_32: "ii", ev.opMove32_F: "if", ev.opMoveF_32: "fi", ev.opMoveF_F: "ff"}
SUMS = {op: (kind, f) for names, kind in (("8", "b"), ("32", "i"), ("F", "f"))
        for name, f in (("Add", operator.add), ("Sub", operator.sub), ("Mul", operator.mul), ("Div", operator.truediv))
        if (op := getattr(ev, f"op{name}{names}", None))}
JUMPS = {op: (kind, f) for names, kind in (("8", "b"), ("32", "i"), ("F", "f"))
         for name, f in (("Eq", operator.eq), ("Neq", operator.ne), ("Lt", operator.lt), ("Gt", operator.gt),
                         ("Lteq", operator.le), ("Gteq", operator.ge))
         if (op := getattr(ev, f"opJr_{name}{names}", None))}


def run(source, touch=lambda ms: 0, light=lambda ms: 0, limit=5000, remote=None, settle=0, sensors=None):
    """Follow the lesson's own thread in the compiled file. Return its motor commands and when they came.

    A remote gives the codes of its four channels, on port 4. With settle, the sensor starts
    in another mode and has no data for that many milliseconds after the change.
    Other sensors are a type and a raw or percent reading for each port from 1."""
    sensors, modes = sensors or {}, {}
    image = NativeLesson(Lesson.from_python(source).program).compile()
    start, _, _, size = THREAD.unpack_from(image, IMAGE.size + THREAD.size)
    space = {0: bytearray(size + 4), 0x20: bytearray(IMAGE.unpack_from(image)[4] + 4)}
    pc, now, sent = start, 0, []
    mode, ready = 0 if settle else 2, 0

    def place():
        nonlocal pc
        head = image[pc]
        pc += 1
        if not head & 0x80:
            return head & 0x20, head & 0x1F
        width = head & 3
        pc += width
        return head & 0x20, int.from_bytes(image[pc - width:pc], "little")

    def read(kind):
        nonlocal pc
        head = image[pc]
        if head & 0x40:
            where, offset = place()
            value, = struct.unpack_from("<" + kind, space[where], offset)
            return value
        pc += 1
        if not head & 0x80:
            return head - 64 if head & 0x20 else head
        width = {1: 1, 2: 2, 3: 4}[head & 3]
        pc += width
        raw = image[pc - width:pc]
        return struct.unpack("<f", raw)[0] if kind == "f" else int.from_bytes(raw, "little", signed=True)

    def write(kind, value):
        where, offset = place()
        struct.pack_into("<" + kind, space[where], offset, value if kind == "f" else int(value))

    while now < limit:
        op, at = image[pc:pc + 1], pc
        pc += 1
        if op == ev.opObject_End:
            return sent
        if op in MOVES:
            value = read(MOVES[op][0])
            write(MOVES[op][1], value)
        elif op in SUMS:
            kind, f = SUMS[op]
            value = f(read(kind), read(kind))
            write(kind, value)
        elif op in JUMPS or op in (ev.opJr, ev.opJr_True, ev.opJr_False, ev.opJr_Nan):
            if op in JUMPS:
                kind, f = JUMPS[op]
                go = f(read(kind), read(kind))
            else:
                go = (True if op == ev.opJr else math.isnan(read("f")) if op == ev.opJr_Nan
                      else bool(read("b")) == (op == ev.opJr_True))
            step = read("i")
            pc += step if go else 0
        elif op == ev.opStrings:
            # A constant message is copied into a function return slot. There is no listener.
            if read("b") != ev.DUPLICATE[0] or image[pc] != 0x80:
                raise AssertionError("expected a literal string")
            pc = image.index(0, pc + 1) + 1
            place()
        elif op == ev.opMath:
            what, value = read("b"), read("f")
            write("f", {3: math.floor, 4: math.ceil, 6: abs,
                        5: lambda x: math.copysign(math.floor(abs(x) + .5), x)}[what](value))
        elif op == ev.opInput_Device:
            if read("b") != 5:
                raise AssertionError("only the device type is needed")
            read("b")
            port = read("b")
            write("b", sensors[port + 1][0] if port + 1 in sensors else LARGE_MOTOR if port >= 16 else TOUCH if port == 0 else INFRARED if port == 3 else COLOR)
            write("b", modes.get(port, 0) if port + 1 in sensors else mode if port == 3 else 0)
        elif op == ev.opInput_Read:
            _, port, _, modes[port] = (read("b") for _ in range(4))
            write("b", sensors[port + 1][1](now) if port + 1 in sensors else 100 * touch(now) if port == 0 else light(now))
        elif op == ev.opInput_ReadExt:
            _, port, _, wanted, _, count = (read("b") for _ in range(6))
            modes[port] = wanted
            if port == 3 and mode != wanted:
                mode, ready = wanted, now + settle
            for value in ([sensors[port + 1][1](now)] if port + 1 in sensors else [light(now)] * count if port != 3 else remote(now) if now >= ready else [-2 ** 31] * count):
                write("i", value)
        elif op == ev.opInput_Test:
            read("b")
            write("b", read("b") == 3 and 4 not in sensors and now < ready)
        elif op == ev.opTimer_Wait:
            now += read("i")
            write("i", now)
        elif op == ev.opTimer_Read:
            write("i", now)
        elif op == ev.opTimer_Ready:
            read("i")
        elif op in (ev.opOutput_Get_Count, ev.opOutput_Test):
            # A measured move finishes by the first poll.
            read("b")
            read("b")
            write("i" if op == ev.opOutput_Get_Count else "b", 0)
        elif op in (ev.opOutput_Step_Sync, ev.opOutput_Time_Sync):
            _, ports, speed, turn, _, _ = (read("i") for _ in range(6))
            sent.append((now, "drive", ports, speed, turn))
        elif op == ev.opOutput_Time_Speed:
            _, ports, speed, *_ = (read("i") for _ in range(7))
            sent.append((now, "run", ports, speed))
        elif op == ev.opOutput_Stop:
            _, ports, _ = (read("b") for _ in range(3))
            sent.append((now, "stop", ports))
        else:
            raise AssertionError(f"unexpected instruction {op.hex()} at {at}")
    return sent


class Until(unittest.TestCase):
    PRESSED = {"touch1": [[0, 0], [2, 1]]}

    def simulate(self, source, inputs, seconds=5):
        return Lesson.from_python(source).simulate(inputs, seconds)

    def test_message_runs_even_without_receivers(self):
        for action in ("broadcast", "broadcast_wait"):
            source = ("def message():\n    robot.motor_stop('A')\n    return 'done'\n"
                      f"robot.motor_start_at('A', 25)\nrobot.{action}(message())\nrobot.wait(1)")
            self.assertEqual(run(source, lambda _: 0), [(0, "run", 1, 25), (0, "stop", 1)])
            self.assertEqual(self.simulate(source, {})["events"][1][:3], [0, "stop", "A"])

    def test_one_speed_for_multiple_motors(self):
        source = ("def speed():\n    robot.motor_at('D', 1, 'seconds', 20)\n    return 20\n"
                  "robot.motor_speed('AB', speed())")
        self.assertEqual(run(source, lambda _: 0), [(0, "run", 8, 20)])
        self.assertEqual(self.simulate(source, {})["seconds"], 1)

    def test_simulator_starts_once_and_stops(self):
        result = self.simulate("robot.drive_until(robot.pressed(1), 0, 30)\nrobot.beep(523, 0.1)", self.PRESSED)
        self.assertTrue(result["complete"])
        self.assertEqual([e[:3] for e in result["events"]],
                         [[0, "move", "BC"], [2, "stop", "B"], [2, "stop", "C"], [2, "tone", 523]])
        result = self.simulate("robot.motor_until('AD', robot.pressed(1), -20)", self.PRESSED)
        self.assertEqual([e[1:4] for e in result["events"]][0], ["move", "AD", [-20, -20]])
        self.assertEqual((result["seconds"], result["angles"]["A"]), (2, -400))

    def test_true_at_the_start_means_no_movement(self):
        for source in ("robot.drive_until(robot.pressed(1), 0, 30)", "robot.motor_until('A', robot.pressed(1), 30)"):
            self.assertNotIn("move", [e[1] for e in self.simulate(source, {"touch1": 1})["events"]])
            self.assertEqual({name for _, name, *_ in run(source, lambda ms: 1)}, {"stop"})

    def test_never_true_goes_on(self):
        result = self.simulate("robot.drive_until(robot.pressed(1), 0, 30)", {}, 3)
        self.assertFalse(result["complete"])
        self.assertEqual([e[0] for e in result["events"] if e[1] == "move"], [0])
        self.assertTrue(NativeLesson(Lesson.from_python("robot.drive_until(robot.pressed(1), 0, 30)").program).endless)

    def test_steering_follows_a_sensor(self):
        source = "robot.drive_until(robot.pressed(1), (robot.reflection(3) - 40) * 0.5, 30)"
        result = self.simulate(source, {**self.PRESSED, "reflection3": [[0, 40], [1, 60]]})
        moves = [e for e in result["events"] if e[1] == "move"]
        self.assertEqual([round(m[0], 2) for m in moves], [0, 1])
        self.assertGreater(moves[1][3][0], moves[1][3][1])
        sent = run(source, lambda ms: ms >= 2000, lambda ms: 40 if ms < 1000 else 60)
        self.assertEqual([s[1] for s in sent], ["drive", "drive", "stop", "stop"])
        self.assertEqual((sent[0][0], sent[1][0], sent[2][0]), (0, 1000, 2000))
        self.assertEqual(sent[0][3:], (30, 0))
        self.assertGreater(sent[1][4], 0)       # the right wheel is slower

    def test_the_brick_gets_one_command_for_a_steady_move(self):
        # A repeated command would restart the wheel synchronisation of a straight drive.
        for source in ("robot.drive_until(robot.pressed(1), 0, 30)",
                       "v = 30\nrobot.drive_until(robot.pressed(1), 0, v)"):
            self.assertEqual(run(source, lambda ms: ms >= 2000),
                             [(0, "drive", 6, 30, 0), (2000, "stop", 2), (2000, "stop", 4)])
        self.assertEqual(run("robot.motor_until('A', robot.pressed(1), 30)", lambda ms: ms >= 500),
                         [(0, "run", 1, 30), (500, "stop", 1)])

    def test_a_jittering_value_sends_no_command_twice(self):
        # The readings change in every round, the whole numbers in the command only once.
        light = lambda ms: 40 + ms // 10 % 3 + (50 if ms >= 1000 else 0)
        for source in ("robot.drive_until(robot.pressed(1), 0, 20 + robot.reflection(3) * 0.1)",
                       "robot.drive_until(robot.pressed(1), 0.05 * robot.reflection(3), 30)",
                       "robot.motor_until('A', robot.pressed(1), 20 + robot.reflection(3) * 0.1)"):
            with self.subTest(source):
                sent = [s for s in run(source, lambda ms: ms >= 2000, light) if s[1] != "stop"]
                self.assertEqual([s[0] for s in sent], [0, 1000])
                self.assertNotEqual(sent[0][3:], sent[1][3:])
        still = run("robot.drive_until(robot.pressed(1), 0, robot.reflection(3) * 0.01)", lambda ms: ms >= 500, light)
        self.assertEqual([s[:2] for s in still], [(0, "stop"), (0, "stop"), (500, "stop"), (500, "stop")])

    def test_steering_keeps_its_half_steps(self):
        # The turn ratio is twice the steering, so 12.5 is a command of its own.
        for turn, ratio in ((12, 24), (12.5, 25), (13, 26), (-12.5, -25)):
            source = f"v = 0\nv = {turn}\nrobot.drive_until(robot.pressed(1), v, 40)"
            self.assertEqual(run(source, lambda ms: ms >= 20)[0], (0, "drive", 6, 40, ratio))

    def test_a_speed_set_in_one_slot_counts_in_the_next_round(self):
        source = ("def f():\n    robot.motor_start('A', 'clockwise')\n    return robot.pressed(1)\n"
                  "def g():\n    robot.motor_speed('A', 10)\n    return 30\n"
                  "robot.motor_speed('A', 50)\nrobot.drive_until(f(), 0, g())")
        speeds = [s[3] for s in run(source, lambda ms: ms >= 50) if s[1] == "run"]
        self.assertEqual((speeds[0], set(speeds[1:])), (50, {10}))

    def test_the_wheels_that_started_are_the_ones_that_stop(self):
        source = ("def f():\n    if robot.reflection(3) > 50:\n        robot.wheels('A', 'D')\n"
                  "    return robot.pressed(1)\nrobot.drive_until(f(), 0, 20 + robot.reflection(3) * 0.1)\n"
                  "robot.drive_until(robot.pressed(1), 0, 30)")
        sent = run(source, lambda ms: ms >= 1000, lambda ms: 40 if ms < 500 else 90)
        self.assertEqual(sent, [(0, "drive", 6, 24, 0), (500, "drive", 6, 29, 0),
                                (1000, "stop", 2), (1000, "stop", 4),       # B and C, which drove
                                (1000, "stop", 1), (1000, "stop", 8)])      # the next drive never starts
        source = ("with robot.start():\n    robot.drive_until(robot.pressed(1), 0, 30)\n    robot.wait(1)\n"
                  "with robot.start():\n    robot.wait(0.5)\n    robot.wheels('A', 'D')")
        result = self.simulate(source, self.PRESSED)
        self.assertEqual([e[:3] for e in result["events"]], [[0, "move", "BC"], [2, "stop", "B"], [2, "stop", "C"]])
        self.assertEqual(result["angles"]["A"], 0)

    def test_one_step_with_its_own_faults(self):
        lesson = Lesson.from_python("robot.wait(0.5)\nrobot.drive_until(robot.pressed(1), 0, 30)").robot()
        self.assertEqual(len(lesson.steps()), 2)
        self.assertEqual(lesson.motor_mask, 6)
        for source, message in (("robot.drive_until(robot.pressed(1), 0, 200)", "speed must be"),
                                ("robot.drive_until(robot.pressed(1), 200, 20)", "turn must be"),
                                ("v = 200\nrobot.motor_until('A', robot.pressed(1), v)", "speed must be")):
            with self.subTest(source), self.assertRaisesRegex(ValueError, message) as caught:
                Lesson.from_python(source).robot()
            self.assertIn("until", caught.exception.block["op"])

    def test_a_function_keeps_its_own_inputs(self):
        source = ("def go(speed, side):\n    robot.drive_until(robot.pressed(1), side, speed)\n"
                  "with robot.start():\n    go(30, 0)")
        self.assertEqual(run(source, lambda ms: ms >= 100)[0], (0, "drive", 6, 30, 0))

    def test_a_fault_in_an_unused_answer_ends_the_lesson(self):
        source = "def f():\n    return 1 / z\nz = {}\nf()\nrobot.motor_until('A', robot.pressed(1), 30)"
        for z, moves in ((1, 1), (0, 0)):
            sent = run(source.format(z), lambda ms: ms > 100)
            self.assertEqual(sum(what == "run" for _, what, *_ in sent), moves)


if __name__ == "__main__":
    unittest.main()
