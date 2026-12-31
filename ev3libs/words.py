"""Letters of a text, whole numbers and None in stock EV3 bytecode, for native.Compiler."""

import math
import re

import ev3_dc as ev

from outcomes import Result

from .arrays import real
from .wording import TEXT_LIMIT

WORDS = (TEXT_LIMIT + 2) // 4
NOTHING = "None"            # what a text without a value holds. A number holds NaN.
LARGEST_MODULUS = 2 ** 24   # the largest range in which a DATAF keeps every whole number
WHOLE = {"and": ev.opAnd32, "or": ev.opOr32, "xor": ev.opXor32}
NAN = real(math.nan)


PAIR = 4096                 # a pair of whole numbers is a * PAIR + b, which a DATAF keeps exactly
LARGEST_IN_PAIR = PAIR // 2 - 1
BETWEEN = "\1"              # stands between the two texts of a pair


def quoted(text):
    return b"\x80" + text.encode("ascii") + b"\0"


def power_mod(a, b, n):
    """pow(a, b, n) for the numbers that the EV3 can keep."""
    if not 0 < n <= LARGEST_MODULUS:
        raise ValueError(f"Choose a number from 1 to {LARGEST_MODULUS}")
    try:
        return pow(a, b, n)
    except ValueError:
        raise ValueError("This power has no answer") from None


def pair(a, b):
    """One value for two, as in a set of pairs."""
    if isinstance(a, str) != isinstance(b, str):
        raise ValueError("Use two numbers or two texts in a pair")
    if isinstance(a, str):
        if len(a) + len(b) >= TEXT_LIMIT:
            raise ValueError("The two texts of a pair are too long")
        return a + BETWEEN + b
    for x in (a, b):
        if x is None or x != int(x) or abs(x) > LARGEST_IN_PAIR:
            raise ValueError(f"Use whole numbers from -{LARGEST_IN_PAIR} to {LARGEST_IN_PAIR} in a pair")
    return int(a) * PAIR + int(b)


def unpair(value):
    """The two values of a pair."""
    if isinstance(value, str):
        return tuple(value.split(BETWEEN))
    a = (int(value) + PAIR // 2) // PAIR
    return a, int(value) - a * PAIR


def to_number(text, kind):
    """int(text) or float(text) for digits with a sign and, for float, a point."""
    found = re.fullmatch(r"\s*([+-]?)(\d+)\s*" if kind == "int" else r"\s*([+-]?)(\d+\.?\d*|\.\d+)\s*", text, re.ASCII)
    if not found:
        raise ValueError(f"The text '{text}' is not a number")
    value = (int if kind == "int" else float)(found[2])
    return -value if found[1] == "-" else value


class Words:
    """Steps that look inside a text or work with whole numbers."""

    # Text

    def in_memory(self, v, env):
        """A text that instructions can read letter by letter."""
        code = self.text(v, env)
        if code[:1] != b"\x80":
            return code
        out = self.t.take(4, WORDS)
        self.t.emit(ev.opStrings, ev.DUPLICATE, code, out)
        return out

    def length_of(self, text):
        size, out = self.t.take(2), self.t.take(4)
        self.t.emit(ev.opStrings, ev.GET_SIZE, text, size)
        self.t.emit(ev.opMove16_32, size, out)
        return out

    def character(self, text, position):
        """One letter as a text. READ8 only reaches the first 128 bytes, so read four at once."""
        t = self.t
        word, rest, four, out = (t.take(4) for _ in range(4))
        t.emit(ev.opDiv32, position, 4, word)
        t.emit(ev.opRead32, text, word, four)
        t.emit(ev.opMul32, word, 4, word)
        t.emit(ev.opSub32, position, word, rest)
        t.emit(ev.opMove32_32, 0, out)
        t.emit(ev.opRead8, four, rest, out)
        return out

    def letter(self, a, env):
        t, text = self.t, self.in_memory(a[1], env)
        at = t.take(4)
        t.emit(ev.opSub32, self.integer(a[0], env, -1e9, 1e9), 1, at)
        self.jump(ev.opJr_Lt32, self.fault(Result.ITEM), at, 0)
        self.jump(ev.opJr_Gteq32, self.fault(Result.ITEM), at, self.length_of(text))
        return self.character(text, at)

    def part(self, a, env):
        """The letters from first to last, or as many of them as there are."""
        t, text = self.t, self.in_memory(a[0], env)
        first, last = (self.place_of(self.integer(v, env, -1e9, 1e9)) for v in a[1:])
        size, out, both = self.length_of(text), t.take(4, WORDS), t.take(4, WORDS + 1)
        started, ended = self.label(), self.label()
        self.jump(ev.opJr_Gt32, started, first, 0)
        t.emit(ev.opMove32_32, 1, first)
        t.label(started)
        self.jump(ev.opJr_Lteq32, ended, last, size)
        t.emit(ev.opMove32_32, size, last)
        t.label(ended)
        t.emit(ev.opSub32, first, 1, first)
        t.emit(ev.opStrings, ev.DUPLICATE, quoted(""), out)

        def one(i):
            t.emit(ev.opStrings, ev.ADD, out, self.character(text, i), both)
            t.emit(ev.opStrings, ev.DUPLICATE, both, out)

        self.each(last, one, first)
        return out

    def is_part(self, a, env, yes, no):
        """Does one text stand somewhere in another?"""
        t = self.t
        with self.scratch():
            part, whole = self.in_memory(a[0], env), self.in_memory(a[1], env)
            long, last = self.length_of(part), t.take(4)
            t.emit(ev.opSub32, self.length_of(whole), long, last)
            first, i, at = self.place_of(0), t.take(4), t.take(4)
            search, compare, following, missing = (self.label() for _ in range(4))
            t.label(search)
            self.jump(ev.opJr_Gt32, missing, first, last)
            t.emit(ev.opMove32_32, 0, i)
            t.label(compare)
            self.jump(ev.opJr_Gteq32, yes, i, long)
            t.emit(ev.opAdd32, first, i, at)
            with self.scratch():
                self.jump(ev.opJr_Neq32, following, self.character(part, i), self.character(whole, at))
            t.emit(ev.opAdd32, i, 1, i)
            self.goto(compare)
            t.label(following)
            t.emit(ev.opAdd32, first, 1, first)
            self.goto(search)
            t.label(missing)
        self.goto(no)

    def to_number(self, a, env):
        """int(text) or float(text), letter by letter. The firmware's own step takes 0 for a wrong text."""
        t, bad, out = self.t, self.fault(Result.CONVERT), self.number_slot(0)
        with self.scratch():
            text = self.in_memory(a[0], env)
            end, at = self.length_of(text), self.place_of(0)
            factor, scale, digit = self.number_slot(1), self.number_slot(1), self.number_slot()
            digits, pointed, code, before = self.place_of(0), self.place_of(0), t.take(4), t.take(4)
            left, right, sign, plus, again, number, done = (self.label() for _ in range(7))

            def read(position):
                with self.scratch():
                    t.emit(ev.opMove32_32, self.character(text, position), code)

            t.label(left)
            self.jump(ev.opJr_Gteq32, bad, at, end)
            read(at)
            self.jump(ev.opJr_Gt32, right, code, 32)
            t.emit(ev.opAdd32, at, 1, at)
            self.goto(left)
            t.label(right)
            t.emit(ev.opSub32, end, 1, before)
            read(before)
            self.jump(ev.opJr_Gt32, sign, code, 32)
            t.emit(ev.opMove32_32, before, end)
            self.goto(right)
            t.label(sign)
            read(at)
            self.jump(ev.opJr_Eq32, plus, code, ord("+"))
            self.jump(ev.opJr_Neq32, again, code, ord("-"))
            t.emit(ev.opMoveF_F, real(-1), factor)
            t.label(plus)
            t.emit(ev.opAdd32, at, 1, at)
            t.label(again)
            self.jump(ev.opJr_Gteq32, done, at, end)
            read(at)
            t.emit(ev.opAdd32, at, 1, at)
            if a[1] == "float":
                self.jump(ev.opJr_Neq32, number, code, ord("."))
                self.jump(ev.opJr_Neq32, bad, pointed, 0)
                t.emit(ev.opMove32_32, 1, pointed)
                self.goto(again)
                t.label(number)
            t.emit(ev.opSub32, code, ord("0"), code)
            self.jump(ev.opJr_Lt32, bad, code, 0)
            self.jump(ev.opJr_Gt32, bad, code, 9)
            t.emit(ev.opAdd32, digits, 1, digits)
            t.emit(ev.opMove32_F, code, digit)
            t.emit(ev.opMulF, out, real(10), out)
            t.emit(ev.opAddF, out, digit, out)
            if a[1] == "float":
                self.jump(ev.opJr_Eq32, again, pointed, 0)
                t.emit(ev.opMulF, scale, real(10), scale)
            self.goto(again)
            t.label(done)
            self.jump(ev.opJr_Eq32, bad, digits, 0)
            t.emit(ev.opDivF, out, scale, out)
            t.emit(ev.opMulF, out, factor, out)
        return out

    # Pairs

    def make_pair(self, a, b):
        """One value for two values, which are both numbers or both texts."""
        t = self.t
        if not isinstance(a, bytes) and not isinstance(b, bytes):
            try:
                return float(pair(a, b))
            except ValueError:
                a = self.number_slot(a)
        out, near = self.number_slot(), self.number_slot()
        for x in (a, b):
            t.emit(ev.opMath, ev.FLOOR, real(x), near)
            self.jump(ev.opJr_NeqF, self.fault(Result.VALUE), near, real(x))
            t.emit(ev.opMath, ev.ABS, near, near)
            self.jump(ev.opJr_GtF, self.fault(Result.VALUE), near, real(LARGEST_IN_PAIR))
        t.emit(ev.opMulF, real(a), real(PAIR), out)
        t.emit(ev.opAddF, out, real(b), out)
        return out

    def part_of_pair(self, part, value):
        t, out = self.t, self.number_slot()
        t.emit(ev.opAddF, real(value), real(PAIR / 2), out)
        t.emit(ev.opDivF, out, real(PAIR), out)
        t.emit(ev.opMath, ev.FLOOR, out, out)
        if part == 2:
            t.emit(ev.opMulF, out, real(PAIR), out)
            t.emit(ev.opSubF, real(value), out, out)
        return out

    def make_pair_text(self, a, b):
        t = self.t
        out, all_of_it, size = t.take(4, WORDS * 2), t.take(4, WORDS * 2), t.take(4)
        t.emit(ev.opAdd32, self.length_of(a), self.length_of(b), size)
        self.jump(ev.opJr_Gteq32, self.fault(Result.VALUE), size, TEXT_LIMIT)
        t.emit(ev.opStrings, ev.ADD, a, quoted(BETWEEN), all_of_it)
        t.emit(ev.opStrings, ev.ADD, all_of_it, b, out)
        return out

    def part_of_pair_text(self, part, value):
        t, out, both, at, end = self.t, *(self.t.take(4, WORDS) for _ in range(2)), self.place_of(0), self.t.take(4)
        t.emit(ev.opStrings, ev.DUPLICATE, quoted(""), out)
        t.emit(ev.opMove32_32, self.length_of(value), end)
        again, following, mark, done = (self.label() for _ in range(4))
        found = self.place_of(1)
        t.label(again)
        self.jump(ev.opJr_Gteq32, done, at, end)
        with self.scratch():
            letter = self.character(value, at)
            self.jump(ev.opJr_Eq32, mark, letter, ord(BETWEEN))
            self.jump(ev.opJr_Neq32, following, found, part)
            t.emit(ev.opStrings, ev.ADD, out, letter, both)
            t.emit(ev.opStrings, ev.DUPLICATE, both, out)
            self.goto(following)
        t.label(mark)
        t.emit(ev.opAdd32, found, 1, found)
        t.label(following)
        t.emit(ev.opAdd32, at, 1, at)
        self.goto(again)
        t.label(done)
        return out

    def two_of(self, name):
        """The two items of a list that holds a pair."""
        self.jump(ev.opJr_Neq32, self.fault(Result.SHAPE), self.lists[name][2], 2)
        return self.load(name, 0), self.load(name, 1)

    # Whole numbers

    def counted(self, v, env):
        """A whole number as an int or a DATA32. Yes counts as 1."""
        if self.kinds.of(v, env.kinds) == "b":
            return self.rounded(self.number(v, env, logical=True))
        return self.integer(v, env, -1e9, 1e9)

    def as_number(self, x):
        out = self.number_slot()
        self.t.emit(ev.opMove32_F, x, out)
        return out

    def bits(self, a, env):
        x, y = self.counted(a[1], env), self.counted(a[2], env)
        out = self.t.take(4)
        self.t.emit(WHOLE[a[0]], x, y, out)
        return self.as_number(out)

    def rest(self, x, n, out):
        """What is left of x after a division by n. Both are not negative."""
        self.t.emit(ev.opDiv32, x, n, out)
        self.t.emit(ev.opMul32, out, n, out)
        self.t.emit(ev.opSub32, x, out, out)
        return out

    def gcd(self, a, env):
        t = self.t
        x, y = (self.place_of(self.counted(v, env)) for v in a)
        for v in (x, y):
            positive = self.label()
            self.jump(ev.opJr_Gteq32, positive, v, 0)
            t.emit(ev.opSub32, 0, v, v)
            t.label(positive)
        left, again, done = t.take(4), self.label(), self.label()
        t.label(again)
        self.jump(ev.opJr_Eq32, done, y, 0)
        self.rest(x, y, left)
        t.emit(ev.opMove32_32, y, x)
        t.emit(ev.opMove32_32, left, y)
        self.goto(again)
        t.label(done)
        return self.as_number(x)

    def product_mod(self, x, y, n, out):
        """x * y modulo n. A product of two large numbers does not fit in 32 bits, so take 7 bits at a time."""
        t = self.t
        small, done, part, total = self.label(), self.label(), t.take(4), t.take(4)
        self.jump(ev.opJr_Lteq32, small, n, 46340)
        t.emit(ev.opMove32_32, 0, total)
        for shift in (21, 14, 7, 0):
            t.emit(ev.opMul32, total, 128, total)
            self.rest(total, n, part)
            t.emit(ev.opMove32_32, part, total)
            t.emit(ev.opDiv32, y, 2 ** shift, part)
            t.emit(ev.opAnd32, part, 127, part)
            t.emit(ev.opMul32, part, x, part)
            self.rest(part, n, self.spare)
            t.emit(ev.opAdd32, total, self.spare, total)
            self.rest(total, n, part)       # 128 times this still fits in 32 bits
            t.emit(ev.opMove32_32, part, total)
        t.emit(ev.opMove32_32, total, out)
        self.goto(done)
        t.label(small)
        t.emit(ev.opMul32, x, y, total)
        self.rest(total, n, out)
        t.label(done)

    def power_mod(self, a, env):
        t = self.t
        x, y, n = (self.place_of(self.counted(v, env)) for v in a)
        self.jump(ev.opJr_Lteq32, self.fault(Result.VALUE), n, 0)
        self.jump(ev.opJr_Gt32, self.fault(Result.VALUE), n, LARGEST_MODULUS)
        result, self.spare, left = self.place_of(1), t.take(4), t.take(4)
        ready, again, even, done = (self.label() for _ in range(4))
        self.positive_rest(x, n)
        self.positive_rest(result, n)       # everything is 0 modulo 1
        self.jump(ev.opJr_Gteq32, ready, y, 0)
        self.inverse(x, n)
        t.emit(ev.opSub32, 0, y, y)
        t.label(ready)
        t.label(again)
        self.jump(ev.opJr_Eq32, done, y, 0)
        t.emit(ev.opAnd32, y, 1, left)
        self.jump(ev.opJr_Eq32, even, left, 0)
        self.product_mod(result, x, n, left)
        t.emit(ev.opMove32_32, left, result)
        t.label(even)
        self.product_mod(x, x, n, left)
        t.emit(ev.opMove32_32, left, x)
        t.emit(ev.opDiv32, y, 2, y)
        self.goto(again)
        t.label(done)
        return self.as_number(result)

    def positive_rest(self, x, n):
        """x modulo n as in Python, which is never negative."""
        left, positive = self.t.take(4), self.label()
        self.t.emit(ev.opMove32_32, self.rest(x, n, left), x)
        self.jump(ev.opJr_Gteq32, positive, x, 0)
        self.t.emit(ev.opAdd32, x, n, x)
        self.t.label(positive)

    def inverse(self, x, n):
        """The number that gives 1 when multiplied with x, with the extended algorithm of Euclid."""
        t = self.t
        r, s, u, v = self.place_of(n), self.place_of(x), self.place_of(0), self.place_of(1)
        times, part, again, done = t.take(4), t.take(4), self.label(), self.label()
        t.label(again)
        self.jump(ev.opJr_Eq32, done, s, 0)
        t.emit(ev.opDiv32, r, s, times)
        for first, second in ((r, s), (u, v)):
            t.emit(ev.opMul32, times, second, part)
            t.emit(ev.opSub32, first, part, part)
            t.emit(ev.opMove32_32, second, first)
            t.emit(ev.opMove32_32, part, second)
        self.goto(again)
        t.label(done)
        self.jump(ev.opJr_Neq32, self.fault(Result.MATH), r, 1)
        t.emit(ev.opMove32_32, u, x)
        self.positive_rest(x, n)

    # None

    def is_none(self, v, env, yes, no):
        if isinstance(v, dict) and v["op"] == "nothing":
            return self.goto(yes)
        if not isinstance(v, dict):
            return self.goto(no)
        if self.kinds.of(v, env.kinds) == "t":
            same = self.t.take(1)
            self.t.emit(ev.opStrings, ev.COMPARE, self.text(v, env), quoted(NOTHING), same)
            self.jump(ev.opJr_True, yes, same)
        else:
            self.jump(ev.opJr_Nan, yes, real(self.number(v, env, logical=True)))
        self.goto(no)

    def needs_value(self, *numbers):
        """Python cannot calculate with None. Without None in the lesson there is nothing to check."""
        for x in numbers if self.nothing else ():
            if isinstance(x, bytes):
                self.jump(ev.opJr_Nan, self.fault(Result.MATH), x)

    def equal(self, x, y, yes, no):
        """x == y, where None equals None. NaN equals nothing, not even itself."""
        x, y = real(x), real(y)
        self.jump(ev.opJr_EqF, yes, x, y)
        if self.nothing:
            empty = self.label()
            self.jump(ev.opJr_Nan, empty, x)
            self.goto(no)
            self.t.label(empty)
            self.jump(ev.opJr_Nan, yes, y)
        self.goto(no)
