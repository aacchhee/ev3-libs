"""Pairs in sets and as keys, sorting by a rule, and text that is searched or turned into a number."""

import random
from unittest import TestCase, main

from ev3libs import from_python
from ev3libs.reader import Refusal
from outcomes import Result
from tests.test_order import python, shown
from tests.test_sets import grown, plain
from tests.test_tables import compiled

PART = 1 if __name__ == "__main__" else 6        # python -m tests.test_pairs goes through all of them

# Programs that show the same in Python.
SAME = r"""
s = "12"
if len(s) > 3: s = "x"
robot.write(int(s) + 1, 1)
robot.write(float(s) / 5, 2)
---
for w in "7 -8 +9  012 0".split():
    robot.write(int(w) * 2, 1)
    robot.write(float(w), 1)
---
for w in ["1.5", ".25", "-3.", "  42  ", "100.125", "-0.5"]:
    robot.write(float(w), 1)
---
def f(t):
    return int(t) + 1
robot.write(f("4") + f("50"), 1)
---
s = "Hello World"
for p in ["Hello", "o W", "d", "x", "", "ld!", "World", "Hello World", "Hello World!", "lo", "ll"]:
    robot.write(p in s, 1)
    if p not in s: robot.write("no " + p, 2)
---
vowels = 0
for letter in "programming is fun, yes?":
    if letter in "aeiou": vowels += 1
robot.write(vowels, 1)
---
w = ""
robot.write("a" in w, 1)
robot.write("" in w, 2)
---
digits = [int(c) for c in "31415"]
robot.write(sum(digits), 1)
robot.write(int("7" + "3"), 2)
a, b = "10 20".split()
robot.write(int(a) + float(b), 3)
---
n = 12345
t = 0
for c in str(n):
    t += int(c)
robot.write(t, 1)
robot.write(int(str(n)[0:3]), 2)
---
xs = [3, -1, 2, -2, 0, 3]
robot.write(sorted(xs, key=abs), 1)
robot.write(sorted(xs, key=lambda x: -x), 1)
robot.write(sorted(xs, key=lambda x: x % 2, reverse=True), 1)
xs.sort(key=lambda x: (x - 1) ** 2)
robot.write(xs, 2)
---
names = ["Kim", "Alexander", "Bo", "Eva"]
robot.write(sorted(names, key=len), 1)
names.sort(key=len, reverse=True)
robot.write(names, 1)
names = sorted(names, key=lambda n: len(n))
robot.write(names[0], 1)
---
d = {"a": 3, "b": 1, "c": 2}
robot.write(sorted(d, key=d.get), 1)
robot.write(sorted(d, key=lambda k: d[k], reverse=True), 1)
for k in sorted(d, key=d.get): robot.write(k + str(d[k]), 1)
---
d = {"a": 3, "b": 1, "c": 2}
for k, v in sorted(d.items(), key=lambda kv: kv[1]): robot.write(f"{k} {v}", 1)
for i, (k, v) in enumerate(sorted(d.items(), key=lambda kv: kv[1], reverse=True), 1): robot.write(f"{i} {k} {v}", 1)
k, v = max(d.items(), key=lambda kv: kv[1])
robot.write(k, 1)
robot.write(v, 1)
robot.write(min(d.items(), key=lambda kv: kv[1])[0], 1)
robot.write(max(d.items(), key=lambda kv: kv[1])[1], 1)
---
d = {3: 5, 1: 9, 2: 0}
for k, v in sorted(d.items()): robot.write(k * 10 + v, 1)
names = [k for k, v in sorted(d.items(), key=lambda e: e[1])]
robot.write(names, 1)
m = sorted(d.items())
robot.write(m[0][1], 1)
---
pts = [[3, 1], [1, 2], [2, 0]]
pts = sorted(pts, key=lambda p: p[0])
robot.write(pts, 1)
pts.sort(key=lambda p: p[1])
robot.write(pts, 1)
q = sorted(pts, key=lambda p: p[0] + p[1], reverse=True)
robot.write(q, 1)
robot.write(pts, 1)
best = max(pts, key=lambda p: p[1])
robot.write(best, 1)
a, b = min(pts, key=lambda p: p[0] * p[1])
robot.write(a * 10 + b, 1)
---
pts = [["b", "x"], ["a", "yy"]]
for p in sorted(pts, key=lambda p: len(p[1]), reverse=True): robot.write(p[0], 1)
---
def far(p): return p[0] ** 2 + p[1] ** 2
pts = [[3, 1], [1, 2], [2, 0]]
for x, y in sorted(pts, key=far): robot.write(x * 10 + y, 1)
def cost(n): return (n - 4) ** 2
robot.write(sorted(range(6), key=cost), 1)
robot.write(min(range(6), key=cost), 1)
---
def order(xs):
    xs.sort(key=lambda x: -x)
    return sorted(xs, key=abs)
a = [1, -5, 3]
robot.write(order(a), 1)
robot.write(a, 1)
---
s = {5, 3, 9}
robot.write(sorted(s, key=lambda x: -x), 1)
g = {"a": [3, -4, 1], "b": [2]}
g["a"].sort(key=abs)
robot.write(g["a"], 1)
for k, row in sorted(g.items(), key=lambda e: len(e[1])): robot.write(k + str(row[0]), 1)
for k in sorted(g, key=lambda k: g[k][0], reverse=True): robot.write(k, 1)
---
robot.write(sorted([], key=abs), 1)
xs = []
xs.sort(key=lambda x: x)
robot.write(len(xs), 1)
---
xs = [4, 2, 9]
ys = [0] + sorted(xs, key=lambda x: -x) + [1]
robot.write(ys, 1)
robot.write(sorted(xs, key=None), 1)
robot.write([x * 2 for x in sorted(xs, key=lambda x: -x) if x > 3], 1)
robot.write(sum(sorted(xs, key=abs)[:2]), 1)
---
visited = set()
visited.add((0, 0))
visited.add((1, 2))
visited.add((1, 2))
robot.write(len(visited), 1)
robot.write((1, 2) in visited, 1)
robot.write((2, 1) in visited, 1)
robot.write((2, 1) not in visited, 1)
x, y = 1, 2
robot.write((x, y) in visited, 1)
visited.discard((5, 5))
visited.remove((0, 0))
robot.write(str(visited), 1)
---
s = {(1, 2), (-3, 4), (0, -5)}
t = 0
for x, y in s: t += x * 10 + y
robot.write(t, 1)
t = 0
for p in s: t += p[0] * p[1]
robot.write(t, 1)
for x, y in sorted(s): robot.write(f"{x},{y}", 1)
for x, y in sorted(s, key=lambda p: p[1]): robot.write(f"{x},{y}", 1)
x, y = min(s, key=lambda p: p[0] + p[1])
robot.write(x, 1)
p = max(s, key=lambda p: p[0] + p[1])
robot.write(p[1], 1)
---
d = {}
d[(1, 2)] = 5
d[1, 3] = 6
d[(1, 2)] += 4
p = (1, 3)
d[p] += 1
robot.write(d[(1, 2)], 1)
robot.write(d[1, 3], 1)
robot.write(d.get((4, 4), -1), 1)
robot.write((1, 2) in d, 1)
robot.write(str(d), 1)
for (x, y), v in d.items(): robot.write(x + y + v, 1)
for p, v in d.items(): robot.write(p[0] + p[1] + v, 1)
for x, y in d: robot.write(x * 10 + y, 1)
for p in d.keys(): robot.write(p[1], 1)
del d[p]
robot.write(len(d), 1)
robot.write(d.pop((1, 2)), 1)
robot.write(str(d), 1)
---
from collections import deque
grid = ["S..#", "..##", "...G"]
start, goal = (0, 0), (3, 2)
queue = deque([start])
seen = {start}
dist = {start: 0}
came = {}
while queue:
    x, y = queue.popleft()
    if (x, y) == goal: break
    for dx, dy in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
        nx, ny = x + dx, y + dy
        if 0 <= nx < 4 and 0 <= ny < 3 and grid[ny][nx] != "#" and (nx, ny) not in seen:
            seen.add((nx, ny))
            dist[(nx, ny)] = dist[(x, y)] + 1
            came[(nx, ny)] = (x, y)
            queue.append((nx, ny))
robot.write(dist[goal], 1)
path = [goal]
while path[-1] != start:
    path.append(came[path[-1]])
path.reverse()
robot.write(len(path), 1)
for x, y in path: robot.write(f"{x} {y}", 1)
---
dist = {("A", "B"): 5, ("B", "C"): 7}
dist[("C", "A")] = 1
robot.write(dist[("A", "B")], 1)
a = "B"
b = "C"
robot.write(dist[a, b], 1)
for p, q in dist: robot.write(p + " " + q, 1)
robot.write(str(dist), 1)
s = {("x", "y"), ("", "z")}
robot.write(("", "z") in s, 1)
robot.write(("x", "z") in s, 1)
for w in s: robot.write(len(w), 1)
---
a = {(1, 1), (2, 2)}
b = {(2, 2), (3, 3)}
for x, y in sorted(a | b): robot.write(x, 1)
robot.write(len(a & b), 1)
for x, y in a - b: robot.write(x, 1)
robot.write((3, 3) in a ^ b, 1)
robot.write(a == {(2, 2), (1, 1)}, 1)
a |= {(9, 9)}
robot.write((9, 9) in a, 1)
a.update([(7, 7), (8, 8)])
robot.write(len(a), 1)
robot.write({(1, 1)} <= a, 1)
c = a.copy()
c.clear()
robot.write(len(a) - len(c), 1)
---
def visit(s, p):
    s.add(p)
def near(p, s):
    return (p[0] + 1, p[1]) in s
seen = set()
visit(seen, (3, 4))
visit(seen, (4, 4))
robot.write(near((3, 4), seen), 1)
robot.write(near((4, 4), seen), 1)
def make(n):
    out = set()
    for i in range(n): out.add((i, i * i))
    return out
m = make(4)
robot.write((3, 9) in m, 1)
robot.write(len(m), 1)
---
p = (3, 4)
q = (3, 4)
robot.write(p == q, 1)
robot.write(p != q, 1)
robot.write(p == (3, 5), 1)
walls = [(1, 2), (3, 4)]
robot.write(p in walls, 1)
robot.write((3, 5) in walls, 1)
x = 1
robot.write((x, x + 1) in walls, 1)
r = [1, 2, 3]
robot.write(r == [1, 2, 3], 1)
robot.write(r == [1, 2], 1)
---
s = {(x, y) for x in range(3) for y in range(3) if x != y}
robot.write(len(s), 1)
t = {(y, x) for x, y in s if x > 0}
robot.write(len(t), 1)
d = {(x, 0): x * x for x in range(4)}
robot.write(d[(3, 0)], 1)
pts = [p for p in s if p[0] == 2]
robot.write(len(pts), 1)
xs = [x for x, y in s]
robot.write(sum(xs), 1)
s2 = set(pts)
robot.write(s2 <= s, 1)
s3 = set([(1, 1), (1, 1)])
robot.write(len(s3), 1)
---
s = {(4, 5)}
x, y = s.pop()
robot.write(x + y, 1)
robot.write(len(s), 1)
s.add((6, 7))
p = s.pop()
robot.write(p[1], 1)
robot.write("empty" if not s else "full", 1)
---
g = {(0, 0): [1, 2], (0, 1): [3]}
g[(0, 0)].append(4)
g[0, 1] += [5]
robot.write(sum(g[(0, 0)]), 1)
for p, row in g.items(): robot.write(p[1] + sum(row), 1)
for (x, y), row in g.items(): robot.write(y + len(row), 1)
robot.write(str(g), 1)
robot.write((0, 1) in g, 1)
robot.write(g[0, 1][1], 1)
---
f = {(0, 0): 5, (1, 0): 2, (2, 0): 9}
openset = {(0, 0), (1, 0)}
current = min(openset, key=lambda p: f[p])
robot.write(current[0], 1)
current = min(openset, key=f.get)
openset.remove(current)
robot.write(len(openset), 1)
while openset:
    current = min(openset, key=lambda p: f[p])
    openset.remove(current)
    robot.write(current[0], 1)
for p in sorted(f, key=f.get): robot.write(p[0], 1)
for (x, y), v in sorted(f.items(), key=lambda e: e[1]): robot.write(x * 10 + v, 1)
---
x = 3
robot.write([x for x in [x, 1]], 1)
---
k = 3
robot.write([k for k in {k}], 1)
---
xs = [1]
xs = [xs for xs in xs]
robot.write(xs, 1)
---
x = 4
a = [x for x in range(x)]
robot.write(a, 1)
robot.write(sum(x * x for x in range(1, x)), 1)
robot.write(x, 1)
---
def f(x):
    return sum([x for x in [x, x + 1]])
robot.write(f(3), 1)
x = 5
def g():
    x = 2
    y = [x * 2 for x in [x, x + 1]]
    return y[0] + y[1]
robot.write(g(), 1)
---
s = "abc"
robot.write([s for s in s], 1)
r = [2, 1]
robot.write([r for r in r + [7]], 1)
robot.write([r for r in sorted(r)], 1)
---
x = [1, 2]
robot.write([x + 1 for x in [x * 2 for x in x]], 1)
robot.write([y for y in [y * 2 for y in x]], 1)
def f(m):
    x = 3
    return [x + m for x in range(x) for m in range(x)]
robot.write(f(1), 1)
---
# The brightest places first, with ties in their first order
light = {(0, 0): 12, (1, 0): 40, (0, 1): 40, (1, 1): 7}
for (x, y), v in sorted(light.items(), key=lambda e: e[1], reverse=True):
    robot.write(f"{x} {y}: {v}", 1)
where = max(light, key=light.get)
robot.write(where[0], 1)
---
moves = {"up": (0, 1), "right": (1, 0)}
pos = (0, 0)
been = [pos]
for m in "up right up".split():
    dx, dy = moves[m]
    pos = (pos[0] + dx, pos[1] + dy)
    been.append(pos)
robot.write(pos == (1, 2), 1)
robot.write(len(set(been)), 1)
robot.write((0, 1) in been, 1)
robot.write((2, 2) in been, 1)
---
def neighbours(p):
    out = []
    for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
        q = (p[0] + dx, p[1] + dy)
        if 0 <= q[0] < 4 and 0 <= q[1] < 4 and q not in walls:
            out.append(q)
    return out
walls = {(1, 0), (1, 1), (1, 2)}
start = (0, 0)
goal = (3, 0)
g = {start: 0}
came = {}
todo = [start]
done = set()
def h(p):
    return abs(p[0] - goal[0]) + abs(p[1] - goal[1])
while todo:
    here = min(todo, key=lambda p: g[p] + h(p))
    todo.remove(here)
    if here == goal:
        break
    done.add(here)
    for q in neighbours(here):
        if q in done:
            continue
        new = g[here] + 1
        if q not in g or new < g[q]:
            g[q] = new
            came[q] = here
            if q not in todo:
                todo.append(q)
robot.write(g[goal], 1)
path = [goal]
while path[-1] != start:
    path.append(came[path[-1]])
for p in reversed(path):
    robot.write(str(p[0]) + "," + str(p[1]), 1)
---
maze = {(0, 0): "free", (1, 0): "wall"}
x = 1
if maze.get((x, 0)) == "wall": robot.write("bump", 1)
if maze.get((x, 5)) is None: robot.write("new", 1)
maze[(x, 5)] = "free"
count = 0
for p in maze:
    if maze[p] == "free": count += 1
robot.write(count, 1)
seen = {}
seen[(1, 1)] = True
robot.write(seen[(1, 1)], 1)
if (1, 1) in seen and seen[(1, 1)]: robot.write("ok", 1)
---
moves = [(0, 1), (1, 0), (0, -1), (-1, 0)]
pos = (5, 5)
been = {pos}
heading = 0
for i in range(30):
    dx, dy = moves[heading]
    pos = (pos[0] + dx, pos[1] + dy)
    if pos in been: robot.write("again", 1); break
    been.add(pos)
    if i % 3 == 2: heading = (heading + 1) % 4
robot.write(len(been), 1)
low = min(x for x, y in been)
robot.write(low, 1)
---
colors = {"red": 3, "blue": 8, "green": 5}
top = sorted(colors, key=colors.get, reverse=True)[:2]
robot.write(top, 1)
best = max(colors, key=colors.get)
robot.write(best, 1)
line = "12,40,7"
nums = [int(n) for n in line.split(",")]
robot.write(sum(nums), 1)
speed = "speed=45"
if "=" in speed:
    name, value = speed.split("=")
    robot.write(int(value) + 5, 1)
---
readings = [(0, 41.5), (90, 12.25), (180, 70.0)]
a, dist = min(readings, key=lambda r: r[1])
robot.write(a, 1)
for angle, d in sorted(readings, key=lambda r: r[1], reverse=True): robot.write(angle, 1)
---
s = [(1, 2), (3, 4)]
s.remove((1, 2))
robot.write(len(s), 1)
s.append((5, 6))
for p in [p for p in s]:
    if p[0] == 5: s.remove(p)
robot.write(len(s), 1)
---
from collections import deque
walls = {(1, 0), (1, 1)}
start, goal = (0, 0), (2, 0)
came = {start: start}
q = deque([start])
while q:
    x, y = q.popleft()
    if (x, y) == goal:
        break
    for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
        a, b = x + dx, y + dy
        if 0 <= a < 3 and 0 <= b < 3 and (a, b) not in walls and (a, b) not in came:
            came[(a, b)] = (x, y)
            q.append((a, b))
steps = 0
p = goal
while p != start:
    p = came[p]
    steps += 1
robot.write(steps, 1)
names = sorted(["ccc", "a", "bb"], key=len)
robot.write(names[0] + names[2], 2)
if "ed" in "red":
    robot.write(int("12") + float("1.5"), 3)
---
pts = [(3, 1), (1, 2)]
best = pts[0]
for p in pts:
    if p[0] < best[0]:
        best = p
robot.write(best[0], 1)
---
pos = (1, 1)
seen = set()
for i in range(3):
    old = pos
    pos = (pos[0] + 1, pos[1])
    seen.add(old)
robot.write(len(seen), 1)
---
path = []
p = (1, 2)
path.append(p)
last = path[-1]
prev = last
robot.write(prev[0], 1)
---
p = (1, 2)
p = p
robot.write(p[0], 1)
---
grid = [[0] * 3 for i in range(3)]
start, goal = (0, 0), (2, 1)
p = goal
grid[p[0]][p[1]] = 5
p = start
grid[p[0]][p[1]] = 7
robot.write(grid[2][1] + grid[0][0], 1)
"""

# What the reader refuses, and why.
REFUSED = r"""
ListCopy
a = [1, 2]
b = a
b.append(3)
robot.write(len(a), 1)
---
ListCopy
a = [1, 2]
b = a
a[0] = 5
robot.write(b[0], 1)
---
ListCopy
m = [[1, 2], [3, 4]]
p = m[0]
q = p
m[0][0] = 9
robot.write(q[0], 1)
---
ListCopy
p = [1, 2]
m = []
m.append(p)
q = p
m[0][0] = 9
robot.write(q[0], 1)
---
ListCopy
def f(x):
    x.append(3)
a = [1, 2]
b = a
f(a)
robot.write(len(b), 1)
---
PairList
s = set()
s.add([1, 2])
---
PairList
p = [1, 2]
s = {p}
---
PairItems
s = {(1, 2, 3)}
---
PairItems
s = {("a", 3)}
---
PairMixed
s = {(1, 2), 3}
---
PairMixed
s = {(1, 2)}
x = 3 in s
---
PairMixed
d = {}
d[(1, 2)] = 3
d[4] = 5
---
PairMixed
s = {1, 2}
s.update([(1, 2)])
---
SortKey
p = [(1, 2), (0, 1)]
q = sorted(p)
---
SortKey
p = [(1, 2), (0, 1)]
p.sort()
---
SortKey
p = [(1, 2), (0, 1)]
q = sorted(p, key=lambda x: (x[1], x[0]))
---
SortText
w = ["ab", "c"]
q = sorted(w, key=lambda x: x[0])
---
KeyInput
d = {"a": 1}
for k, v in sorted(d.items(), key=lambda a, b: a): robot.write(v, 1)
---
KeyInput
d = {"a": 1}
for k, v in sorted(d.items(), key=len): robot.write(v, 1)
---
ListUse
s = {(1, 2)}
x = min(s)
---
KeyRow
a = [1, 2]
b = [3, 1]
x = sorted(zip(a, b), key=lambda p: p[1])
---
LoopResize
s = {(1, 2)}
for x, y in s: s.add((x + 1, y))
"""

# Lessons that stop, with the name of the fault. Python stops there, too.
FAULTS = {
    "s = {(1, 2)}\ns.remove((2, 1))": "ITEM",
    "d = {(1, 2): 3}\nrobot.write(d[(2, 1)], 1)": "ITEM",
    "s = {(1, 2)}\ns.pop()\nx, y = s.pop()": "ITEM",
    "s = [(1, 2)]\ns.remove((2, 1))": "ITEM",
    **{f"for w in ['4', {w!r}]:\n    x = int(w)": "CONVERT" for w in (
        "", " ", "a", "1 2", "--3", "-", "1.5", "2x", "+", "1-")},
    **{f"for w in ['4', {w!r}]:\n    x = float(w)": "CONVERT" for w in ("", ".", "1.2.3", "-.", "1,5", "e")},
}
# These work in Python. A pair of numbers is kept as one number, so both are whole and not too large.
LIMITS = {
    "x = (2048, 0)\ns = {x}": "VALUE",
    "x = (0, -2048)\ns = {x}": "VALUE",
    "x = (0.5, 1)\ns = {x}": "VALUE",
    "x = (2047, -2047)\ns = {x}\nassert x in s": "DONE",
    "a = 'x' * 150\ns = {(a, a)}": "VALUE",
    "for w in ['1e5', '4']:\n    x = float(w)": "CONVERT",
}

START = """def near(p, q):
    return {(x, y) for x, y in q if abs(x - p[0]) + abs(y - p[1]) < 2}
def visit(q, p):
    if p not in q:
        q.add(p)
def cost(p):
    return p[0] * 3 - p[1]
s = {(1, 2), (0, 3), (-1, 0)}
t = {(2, 2), (0, 3)}
d = {(1, 2): 4, (0, 0): 7}
g = {(0, 0): [1, 2], (1, 2): [3]}
r = {(5, 5): (1, 1)}
pts = [(1, 2), (3, 0), (0, 3)]
e = {'a': 3, 'bb': 1, 'c': 2}
a = [4, -2, 3]
w = 'way 12 to go'
words = ['12', '7', '-30']
p = (1, 2)
x = 1
y = 2
"""
END = """for q in sorted(s):
    robot.write(q[0] * 100 + q[1], 9)
for i, j in sorted(t):
    robot.write(i * 100 + j, 9)
robot.write(str(d), 9)
robot.write(str(g), 9)
for q in sorted(r):
    robot.write(q[0] * 100 + q[1] * 10 + r[q][0] + r[q][1], 9)
for i, j in pts:
    robot.write(i * 100 + j, 9)
robot.write(p[0] * 100 + p[1], 9)
robot.write(a, 9)
robot.write(x * 100 + y, 9)
"""
PARTS = {
    "n": ("1", "2", "0", "-1", "3", "x", "y", "x + 1", "len(a)", "y % 3"),
    "pair": ("(<n>, <n>)", "p", "(x, y)", "(1, 2)", "(0, 3)", "pts[0]", "pts[-1]", "(p[1], p[0])", "(x + <n>, y)"),
    "set": ("s", "t", "{<pair>, <pair>}", "(<set> & <set>)", "(<set> | <set>)", "(<set> - <set>)", "(<set> ^ <set>)",
            "{(j, i) for i, j in <set>}", "{q for q in <set> if q[0] > 0}", "set(pts)", "near(<pair>, s)", "set(d)",
            "s.union(<set>)", "s.union(pts)", "{(i, i % 2) for i in a}", "t.copy()", "(s - s)"),
    "rows": ("[<pair>, <pair>]", "sorted(<set>)", "sorted(pts, key=lambda q: <by>)", "[q for q in pts if q != <pair>]",
             "sorted(sorted(<set>), key=cost, reverse=True)", "sorted(d, key=d.get)", "[(j, i) for i, j in pts]"),
    "by": ("q[0]", "q[1]", "q[0] * q[1]", "abs(q[0] - x)", "-q[0]", "q[1] % 2", "cost(q)"),
    "list": ("a", "sorted(a, key=abs)", "sorted(a, key=lambda v: v % 3, reverse=True)", "[int(c) for c in words]",
             "[i for i, j in pts]", "g.get(<pair>, [])", "[v for k, v in sorted(e.items(), key=lambda z: -z[1])]"),
    "words": ("words", "sorted(e, key=e.get)", "sorted(words, key=len)", "sorted(words, key=int)",
              "[k for k, v in sorted(e.items(), key=lambda z: z[1])]"),
    "text": ("w", "'a'", "'12'", "w[2:6]", "words[0]", "'to'", "'go' + words[1]", "''"),
    "test": ("<pair> in <set>", "<pair> not in s", "<pair> in d", "<pair> in g", "<pair> == <pair>", "p != <pair>",
             "<pair> in pts", "<text> in <text>", "<text> not in w", "<set> == <set>", "<set> <= <set>", "not s",
             "<test> and <test>", "<test> or <test>", "x < y", "any(q in s for q in pts)",
             "all(<pair> != q for q in pts)", "<pair> in d and d[<pair>] > 4"),
    "value": ("x", "<n>", "len(<set>)", "d.get(<pair>, <n>)", "d[<pair>]", "int(words[<n>])", "int(w[4:6])", "len(pts)",
              "min(s, key=lambda q: q[0] * 9 + q[1])[0] if s else 0", "max(e.items(), key=lambda q: q[1])[1]", "g[<pair>][0]",
              "(1 if <test> else 0)", "sum(i * j for i, j in <set>)", "len(g.get(<pair>, []))", "sorted(a, key=abs)[0]",
              "int(float(words[1]) * 2)", "sum(d.values())"),
    "line": ("s = <set>", "t = <set>", "s.add(<pair>)", "t.discard(<pair>)", "s |= <set>", "t -= <set>", "s.update(<set>)",
             "s.update(pts)", "visit(t, <pair>)", "d[<pair>] = <value>", "d[x, y] = <value>", "d[p] = d.get(p, 0) + <n>",
             "if <pair> in d:\n    d[<pair>] += <n>", "g[<pair>] = [<n>, <n>]", "if p in g:\n    g[p].append(<n>)",
             "r[<pair>] = <pair>", "if p in r:\n    p = r[p]", "p = <pair>", "x, y = <pair>", "pts = <rows>",
             "pts.append(<pair>)", "pts.sort(key=lambda q: <by>)", "a = sorted(a, key=lambda v: abs(v - x))",
             "a.sort(key=lambda v: -v)", "x = <value>", "pts.reverse()", "p = min(pts, key=lambda q: <by>)",
             "if len(d) > 1:\n    del d[(0, 0)]", "x, y = max(pts, key=lambda q: <by>)", "robot.write(<value>, 1)",
             "for v in <list>:\n    robot.write(v, 1)", "for k in <words>:\n    robot.write(k, 1)", "robot.write(<test>, 1)",
             "if (1, 2) in s:\n    s.remove((1, 2))"),
    "block": ("<line>", "if <test>:\n    <line>\nelse:\n    <line>", "for x, y in sorted(<set>):\n    <line>",
              "for q in <rows>:\n    robot.write(q[0] - q[1], 1)\n    x = q[0]", "for (i, j), v in d.items():\n    x = (x + i * j + v) % 9",
              "for q, v in sorted(d.items(), key=lambda z: z[1]):\n    robot.write(q[1] + v, 1)",
              "for q, row in g.items():\n    x = (x * 3 + q[0] + sum(row)) % 11", "for k, v in sorted(e.items(), key=lambda z: -z[1]):\n    robot.write(k + str(v), 1)",
              "n = 0\nwhile n < 3 and p not in s:\n    n += 1\n    <line>", "for i, q in enumerate(sorted(<set>)):\n    x = i + q[1]"),
}


def program(chance):
    return START + "\n".join(grown(chance, "block", parts=PARTS) for _ in range(chance.randint(3, 8))) + "\n" + END


class Pairs(TestCase):
    def test_programs(self):
        for source in SAME.strip("\n").split("\n---\n"):
            with self.subTest(source=source):
                expected = python(source + "\n")
                self.assertEqual(shown(source + "\n"), expected)
                self.assertEqual(compiled(source + "\n"), (expected, Result.DONE))

    def test_refusals(self):
        for case in REFUSED.strip("\n").split("\n---\n"):
            code, source = case.split("\n", 1)
            with self.subTest(source=source):
                with self.assertRaises(Refusal) as found:
                    from_python(source + "\n")
                self.assertEqual(found.exception.code, code)

    def test_faults(self):
        for source, name in {**FAULTS, **LIMITS}.items():
            with self.subTest(source=source):
                self.assertEqual(compiled(source)[1].name, name)
                if source in FAULTS:
                    self.assertRaises((ValueError, KeyError), python, source)
                if name == "DONE":
                    shown(source)
                else:
                    self.assertRaises(ValueError, shown, source)

    def test_random(self):
        chance, kept = random.Random(3), 0
        for _ in range(1500 // PART):
            source = program(chance)
            try:
                expected = python(source)
            except (ValueError, KeyError, IndexError, TypeError):
                continue
            if not all(map(plain, expected)):
                continue
            with self.subTest(source=source):
                try:
                    found = shown(source)
                except Refusal as error:
                    self.assertIn(error.code, ("RowCopy", "ListCopy", "ArrayCopy", "StoreFirst", "ListUse", "LoopResize"))
                    continue
                self.assertEqual(found, expected)
                kept += 1
                if kept % 4 == 0:
                    lines, result = compiled(source)
                    self.assertEqual(([x[:23] for x in lines], result), ([x[:23] for x in expected], Result.DONE))
        self.assertGreater(kept, 500 // PART)


if __name__ == "__main__":
    main()
