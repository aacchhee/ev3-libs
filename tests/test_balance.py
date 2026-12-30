"""Decode the entire image, including branches the dynamic tests may miss."""
import struct
import unittest
from dataclasses import replace

from ev3libs.balance import BalanceSettings, BalanceProgram, balance_test


def decode(image):
    magic, size, version, threads, shared = struct.unpack_from("<4sIHHI", image)
    if (magic, size, version, threads, shared) != (b"LEGO", len(image), 104, 2, 32):
        raise AssertionError("unexpected image")
    pc = 40

    def operand():
        nonlocal pc
        tag = image[pc]
        pc += 1
        if tag == 128:
            end = image.index(0, pc)
            pc, text = end + 1, image[pc:end]
            return text
        if tag & 128:
            width = {1: 1, 2: 2, 3: 4}[tag & 3]
            pc += width
            value = int.from_bytes(image[pc-width:pc], "little", signed=not tag & 64)
        else:
            value = tag & 31 if tag & 64 else tag - 64 if tag & 32 else tag
        if tag & 64:
            return ("G" if tag & 32 else "L", value)
        return value

    fixed = {4: 1, 5: 1, 10: 0, 64: 1, 65: 2, 66: 2, 67: 2,
             0x85: 2, 0x86: 1, 0x87: 1, 0x9B: 3, 0xA3: 3, 0xAD: 7,
             0xB3: 3, 0xC2: 3, 0xC3: 3}
    subcodes = {0x7D: {2: 3, 5: 2, 12: 4}, 0x81: {1: 1}, 0x83: {9: 2},
                0x84: {0: 0, 1: 0, 5: 4, 8: 6, 17: 1}, 0x8D: {6: 2}, 0x94: {1: 3},
                0x99: {5: 4}, 0xC0: {2: 2, 6: 3, 7: 1}, 0xC1: {3: 2}}
    for task in range(2):
        start, owner, trigger, local = struct.unpack_from("<IHHI", image, 16 + task*12)
        if (start, owner, trigger, local % 4) != (pc, 0, 0, 0):
            raise AssertionError("invalid object")
        visited, targets = set(), set()
        while True:
            address = pc
            visited.add(address)
            op = image[pc]
            pc += 1
            args = []
            if op in subcodes:
                args.append(operand())
                count = subcodes[op][args[0]]
            elif op == 0x9E:
                args = [operand() for _ in range(6)]
                count = args[-1]
            elif 16 <= op <= 31 or 100 <= op <= 123:
                count = 3
            elif 48 <= op <= 63:
                count = 2
            else:
                count = fixed[op]  # Includes only STOP and TIME_POWER as writes.
            args.extend(operand() for _ in range(count))
            for x in args:
                if isinstance(x, tuple) and x[1] >= (local if x[0] == "L" else shared):
                    raise AssertionError("reference out of range")
            if 64 <= op <= 67 or 100 <= op <= 123:
                targets.add(pc + args[-1])
            yield task, address, op, args
            if op == 10:
                break
        if not targets <= visited:
            raise AssertionError("branch outside object or into operand")
    if pc != len(image):
        raise AssertionError("trailing instructions")


class BalanceTests(unittest.TestCase):
    cfg = BalanceSettings("B", "C", 3, 50, (8, .6, 100, 310), -1, 1, -1,
                          arms="D", color=2, ultrasonic=1, infrared=4)

    def test_layout(self):
        for opts in (dict(left="C"), dict(left=1), dict(arms="B"), dict(gyro="A"),
                     dict(gyro=True), dict(infrared=3), dict(left_sign=0), dict(gyro_sign=False),
                     dict(diameter_mm=float("nan")), dict(gains=(1, 2, 3, -1))):
            with self.assertRaises(ValueError):
                replace(self.cfg, **opts)

    def test_sequence(self):
        b = BalanceProgram(replace(self.cfg, color=None, arms=None, infrared=None))
        with self.assertRaises(ValueError):
            b.stand_still(1)
        b.start_balancing(5)
        for call in (b.start_balancing, b.compile, b.stop_balancing, lambda: b.drive(11, seconds=1),
                     lambda: b.drive(1, arms=10, seconds=.1), lambda: b.follow_colors(1),
                     lambda: b.remote_control(1), lambda: b.stand_still(6)):
            with self.assertRaises(ValueError):
                call()
        b.stand_still(5)
        b.stop_balancing()
        with self.assertRaises(ValueError):
            b.drive(0, seconds=1)
        self.assertEqual(b.compile(), b.compile())

    def test_power_and_ports(self):
        b = BalanceProgram(self.cfg)
        b.start_balancing()
        b.drive(-5, steering=4, arms=15, seconds=.2)
        b.follow_colors(2)
        b.remote_control(2)
        b.stop_balancing()
        for image, masks, ports in [(b.compile(), {2, 4, 8}, {0, 1, 2, 3}),
                                    (balance_test(self.cfg), {2, 4}, {2})]:
            ops = list(decode(image))
            self.assertEqual({a[1] for _, _, op, a in ops if op == 0x9E}, ports)
            self.assertEqual({a[1] for _, _, op, a in ops if op == 0xAD}, masks)
            for task, _, op, args in ops:
                if op == 0xAD:
                    self.assertEqual((task, args[0], args[3:]), (0, 0, [0, 40, 0, 0]))
                if op == 0xA3:
                    self.assertEqual(args, [0, sum(masks), 0])
                if op == 0x9E and args[1] == 2:
                    self.assertEqual((task, args[3:6]), (0, [1, 18, 1]))
