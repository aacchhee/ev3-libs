"""Tables and matrices in stock EV3 bytecode, for native.Compiler.

The EV3 only knows arrays with one dimension. A table keeps its rows one after the
other, with the number of rows in the place of a list's size and the number of columns
beside it. Every value is a DATAF, so a matrix has about seven digits.
"""

import math
import struct

import ev3_dc as ev

from outcomes import Result

from .reader import LIST_LIMIT


def real(x):
    """A DATAF operand from a number or an encoded one."""
    return x if isinstance(x, bytes) else b"\x83" + struct.pack("<f", x)


class Arrays:
    """Steps that work on whole tables, matrices and vectors."""

    # Small instruction sequences

    def each(self, stop, body, start=0):
        """Run some instructions for start, start + 1, … up to but not including stop."""
        t, again, done = self.t, self.label(), self.label()
        i = self.place_of(start)
        t.label(again)
        self.jump(ev.opJr_Gteq32, done, i, stop)
        with self.scratch():
            body(i)
        t.emit(ev.opAdd32, i, 1, i)
        self.goto(again)
        t.label(done)

    def place_of(self, value=0):
        """A DATA32 of its own that starts with this value."""
        out = self.t.take(4)
        self.t.emit(ev.opMove32_32, value, out)
        return out

    def product(self, a, b):
        out = self.t.take(4)
        self.t.emit(ev.opMul32, a, b, out)
        return out

    def offset(self, width, row, column):
        """Where an item stands among all items of a table."""
        out = self.product(row, width)
        self.t.emit(ev.opAdd32, out, column, out)
        return out

    def count_of(self, name):
        """How many items a list or a table has."""
        size = self.lists[name][2]
        return self.product(size, self.widths[name]) if name in self.widths else size

    def sizes(self, name, upright=False):
        """Rows and columns. A vector is one row, or upright one column."""
        size = self.lists[name][2]
        return (size, self.widths[name]) if name in self.widths else (size, 1) if upright else (1, size)

    def same(self, a, b):
        self.jump(ev.opJr_Neq32, self.fault(Result.SHAPE), a, b)

    def sized(self, name, rows, columns):
        """Note the size of a finished result. A vector has only one."""
        t, size = self.t, self.lists[name][2]
        if name in self.widths:
            t.emit(ev.opMove32_32, columns, self.widths[name])
            t.emit(ev.opMove32_32, rows, size)
        else:
            t.emit(ev.opMul32, rows, columns, size)

    def fits(self, count):
        self.jump(ev.opJr_Gt32, self.fault(Result.FULL), count, LIST_LIMIT)

    def numeric(self, *names):
        if any(self.lists[name][0] == "t" for name in names):
            from .native import Unsupported
            raise Unsupported("Use a number here, not text")

    # Single items and rows

    def inside(self, index, limit, env):
        """A zero-based position below the limit, or a fault."""
        out = self.t.take(4)
        self.t.emit(ev.opSub32, self.integer(index, env, -1e9, 1e9), 1, out)
        self.jump(ev.opJr_Lt32, self.fault(Result.ITEM), out, 0)
        self.jump(ev.opJr_Gteq32, self.fault(Result.ITEM), out, limit)
        return out

    def cell_at(self, row, column, name, env):
        width = self.widths[name]
        row = self.inside(row, self.lists[name][2], env)
        return self.offset(width, row, self.inside(column, width, env))

    def cell(self, a, env):
        with self.guarded(a[2]):
            return self.load(a[2], self.cell_at(*a, env))

    def columns(self, a, env):
        with self.guarded(a[1]):
            self.inside(a[0], self.lists[a[1]][2], env)
            out = self.number_slot()
            self.t.emit(ev.opMove32_F, self.widths[a[1]], out)
            return out

    def change_table(self, op, a, env):
        t = self.t
        if op == "put":
            row, column, name, value = a
            value = self.element(name, value, env)
            with self.guarded(name):
                self.store(name, self.cell_at(row, column, name, env), value)
        elif op == "row":
            row, name, to = a
            with self.guarded(name, to):
                start = self.offset(self.widths[name], self.inside(row, self.lists[name][2], env), 0)
                self.copied(name, start, to, 0, self.widths[name])
                t.emit(ev.opMove32_32, self.widths[name], self.lists[to][2])
        elif op == "set_row":
            row, name, source = a
            with self.guarded(name, source):
                start = self.offset(self.widths[name], self.inside(row, self.lists[name][2], env), 0)
                self.same(self.widths[name], self.lists[source][2])
                self.copied(source, 0, name, start, self.widths[name])
        elif op == "add_row":
            self.add_row(*a)
        elif op == "delete_row":
            row, name = a
            size, width = self.lists[name][2], self.widths[name]
            with self.guarded(name):
                start = self.offset(width, self.inside(row, size, env), 0)
                left = t.take(4)
                t.emit(ev.opSub32, self.count_of(name), start, left)
                t.emit(ev.opSub32, left, width, left)
                after = t.take(4)
                t.emit(ev.opAdd32, start, width, after)
                self.copied(name, after, name, start, left)
                t.emit(ev.opSub32, size, 1, size)
        elif op == "full":
            value, rows, columns, to = a
            value = self.number_slot(self.number(value, env, logical=True))
            rows, columns = (self.place_of(self.integer(v, env, 0, LIST_LIMIT)) for v in (rows, columns))
            with self.guarded(to):
                count = self.product(rows, columns)
                self.fits(count)
                self.each(count, lambda i: self.store(to, i, value))
                self.sized(to, rows, columns)
        elif op == "identity":
            size, to = a
            size = self.place_of(self.integer(size, env, 0, LIST_LIMIT))
            with self.guarded(to):
                self.identity(size, to)
        elif op == "spread":
            operation, name, value, to = a
            value = self.number_slot(self.number(value, env, logical=True))
            self.numeric(name)
            with self.guarded(name, to):
                self.each(self.count_of(name), lambda i: self.store(to, i, self.spread(
                    operation, self.load(name, i), value)))
                self.sized(to, *self.sizes(name))
        else:
            names = [v for v in a if v in self.lists]
            self.numeric(*names[:-1]) if op != "copy_array" else None
            with self.guarded(*names):
                getattr(self, op)(*a)

    def copied(self, source, start, to, at, count):
        """Copy some items, from the first on."""
        def one(i):
            first, second = self.t.take(4), self.t.take(4)
            self.t.emit(ev.opAdd32, start, i, first)
            self.t.emit(ev.opAdd32, at, i, second)
            self.store(to, second, self.load(source, first))
        self.each(count, one)

    def add_row(self, source, name):
        """The first row says how many items every row has."""
        t = self.t
        size, width, given = self.lists[name][2], self.widths[name], self.lists[source][2]
        with self.guarded(name, source):
            begun = self.label()
            self.jump(ev.opJr_Eq32, self.fault(Result.SHAPE), given, 0)
            self.jump(ev.opJr_Neq32, begun, size, 0)
            t.emit(ev.opMove32_32, given, width)
            t.label(begun)
            self.same(given, width)
            start, end = self.count_of(name), t.take(4)
            t.emit(ev.opAdd32, start, given, end)
            self.fits(end)
            self.copied(source, 0, name, start, given)
            t.emit(ev.opAdd32, size, 1, size)

    def copy_array(self, a, to):
        self.each(self.count_of(a), lambda i: self.store(to, i, self.load(a, i)))
        self.sized(to, *self.sizes(a))

    # Matrices

    def spread(self, operation, x, value):
        if operation == "power":
            return self.power(x, value)
        if operation in ("from", "into"):
            return self.arithmetic({"from": "minus", "into": "divide"}[operation], value, x)
        return self.arithmetic(operation, x, value)

    def combine(self, operation, a, b, to):
        for first, second in zip(self.sizes(a), self.sizes(b)):
            if first != second:
                self.same(first, second)
        self.each(self.count_of(a), lambda i: self.store(to, i, self.arithmetic(
            operation, self.load(a, i), self.load(b, i))))
        self.sized(to, *self.sizes(a))

    def identity(self, size, to):
        count = self.product(size, size)
        self.fits(count)
        self.each(count, lambda i: self.store(to, i, self.number_slot(0)))
        self.each(size, lambda i: self.store(to, self.offset(size, i, i), self.number_slot(1)))
        self.sized(to, size, size)

    def added(self, total, x, y):
        """total += x * y"""
        part = self.number_slot()
        self.t.emit(ev.opMulF, x, y, part)
        self.t.emit(ev.opAddF, total, part, total)

    def dot(self, a, b):
        self.numeric(a, b)
        with self.guarded(a, b):
            count = self.count_of(a)
            self.same(count, self.count_of(b))
            total = self.number_slot(0)
            self.each(count, lambda i: self.added(total, self.load(a, i), self.load(b, i)))
            return self.checked(total)

    def matmul(self, a, b, to):
        t = self.t
        (rows, inner), (height, columns) = self.sizes(a), self.sizes(b, upright=True)
        self.same(inner, height)
        self.fits(self.product(rows, columns))

        def one(i, j):
            total, p, q = self.number_slot(0), self.product(i, inner), self.place_of(j)

            def step(_):
                self.added(total, self.load(a, p), self.load(b, q))
                t.emit(ev.opAdd32, p, 1, p)
                t.emit(ev.opAdd32, q, columns, q)

            self.each(inner, step)
            self.store(to, self.offset(columns, i, j), self.checked(total))

        self.each(rows, lambda i: self.each(columns, lambda j: one(i, j)))
        self.sized(to, rows, columns)

    def transpose(self, a, to):
        rows, columns = self.sizes(a)
        self.each(rows, lambda i: self.each(columns, lambda j: self.store(
            to, self.offset(rows, j, i), self.load(a, self.offset(columns, i, j)))))
        self.sized(to, columns, rows)

    def solve(self, a, b, work, to):
        """Gauss-Jordan elimination. Each step takes the largest number left in its column."""
        t = self.t
        self.same(*self.sizes(a))
        self.copy_array(a, work)
        self.copy_array(b, to)
        size, (height, columns) = self.lists[work][2], self.sizes(to, upright=True)
        self.same(size, height)

        def largest(c):
            """The row with the largest number in column c, from row c on."""
            best, found = self.number_slot(0), self.place_of(c)

            def look(r):
                x, smaller = self.number_slot(), self.label()
                t.emit(ev.opMath, ev.ABS, self.load(work, self.offset(size, r, c)), x)
                self.jump(ev.opJr_LteqF, smaller, x, best)
                t.emit(ev.opMoveF_F, x, best)
                t.emit(ev.opMove32_32, r, found)
                t.label(smaller)

            self.each(size, look, c)
            self.jump(ev.opJr_EqF, self.fault(Result.MATH), best, real(0))
            return found

        def swap(name, width, r, c, start=0):
            def one(k):
                first, second = self.offset(width, r, k), self.offset(width, c, k)
                x, y = self.load(name, first), self.load(name, second)
                self.store(name, first, y)
                self.store(name, second, x)
            self.each(width, one, start)

        def clear(c, r):
            """Take row c away from row r, so that column c becomes 0 there."""
            after = self.label()
            self.jump(ev.opJr_Eq32, after, r, c)
            factor = self.arithmetic("divide", self.load(work, self.offset(size, r, c)),
                                     self.load(work, self.offset(size, c, c)))
            self.jump(ev.opJr_EqF, after, factor, real(0))
            t.emit(ev.opMulF, factor, real(-1), factor)
            for name, width, start in ((work, size, c), (to, columns, 0)):
                def one(k, name=name, width=width):
                    where = self.offset(width, r, k)
                    x = self.load(name, where)
                    self.added(x, factor, self.load(name, self.offset(width, c, k)))
                    self.store(name, where, x)
                self.each(width, one, start)
            t.label(after)

        def column(c):
            with self.scratch():
                r, there = largest(c), self.label()
                self.jump(ev.opJr_Eq32, there, r, c)
                swap(work, size, r, c, c)
                swap(to, columns, r, c)
                t.label(there)
            self.each(size, lambda r: clear(c, r))

        self.each(size, column)

        def finish(r):
            pivot = self.load(work, self.offset(size, r, r))
            self.each(columns, lambda k: self.store(to, self.offset(columns, r, k), self.arithmetic(
                "divide", self.load(to, self.offset(columns, r, k)), pivot)))

        self.each(size, finish)

    def direction(self, y, x):
        """atan2 in degrees. The firmware has only the arctangent of one number."""
        if not isinstance(x, bytes) and not isinstance(y, bytes):
            return math.degrees(math.atan2(y, x))
        t = self.t
        x, y, zero, half = self.number_slot(x), self.number_slot(y), real(0), real(180)
        out, upright, positive, done = self.number_slot(0), self.label(), self.label(), self.label()
        self.jump(ev.opJr_EqF, upright, x, zero)
        t.emit(ev.opDivF, y, x, out)
        t.emit(ev.opMath, ev.ATAN, out, out)
        self.jump(ev.opJr_GtF, done, x, zero)
        self.jump(ev.opJr_GteqF, positive, y, zero)
        t.emit(ev.opSubF, out, half, out)
        self.goto(done)
        t.label(positive)
        t.emit(ev.opAddF, out, half, out)
        self.goto(done)
        t.label(upright)
        self.jump(ev.opJr_EqF, done, y, zero)
        t.emit(ev.opMoveF_F, real(90), out)
        self.jump(ev.opJr_GtF, done, y, zero)
        t.emit(ev.opMoveF_F, real(-90), out)
        t.label(done)
        return out
