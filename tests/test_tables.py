"""Tables, dictionaries and the small numpy: Python, the simulator and the compiled file show the same."""

import random
from unittest import TestCase, main, skipUnless

from ev3libs import Lesson, from_python
from ev3libs.native import NativeLesson
from ev3libs.reader import Refusal
from outcomes import Result
from tests.capture_vm import execute
from tests.test_order import python, shown

try:
    import numpy
except ImportError:
    numpy = None

PART = 1 if __name__ == "__main__" else 5        # python -m tests.test_tables goes through all of them

# Programs that show the same in Python.
SAME = r"""
m = [[7, 2], [3, 4]]
d = {"a": 9}
m[0][0] //= 2
m[1][1] **= 2
m[0][1] %= 2
d["a"] //= 2
d["a"] -= 1
robot.write(str(m), 1)
robot.write(str(d), 1)
---
x = [4, 5]
y = [x * 2 for x in x]
z = [[x, 1] for x in range(2)]
robot.write(str(x), 1)
robot.write(str(y), 1)
robot.write(str(z), 1)
---
import math
for x, y in [(1,2),(-1,2),(-1,-2),(1,-2),(0,1),(0,-1),(1,0),(-1,0),(0,0)]:
    robot.write(round(math.atan2(y, x), 4), 1)
---
from math import *
a = 3
robot.write(round(atan2(a, 4), 4), 1)
---
m = [[1, 2, 3], [4, 5, 6]]
robot.write(m[0][1], 1)
robot.write(m[-1][-1], 1)
m[1][2] = 9
m[0][0] += 5
robot.write(str(m), 2)
robot.write(len(m), 3)
robot.write(len(m[0]), 3)
for i in range(len(m)):
    for j in range(len(m[i])):
        robot.write(m[i][j], 4)
for row in m:
    robot.write(sum(row), 5)
    robot.write(str(row), 5)
for i, row in enumerate(m):
    robot.write(i * 10 + row[0], 5)
for a, b, c in m:
    robot.write(a + b * c, 5)
r = m[1]
robot.write(max(r), 1)
robot.write(sum(m[0]), 1)
robot.write(5 in m[1], 1)
robot.write(str(m[1]), 1)
---
m = []
for i in range(3):
    m.append([i, i * i])
robot.write(str(m), 1)
m.pop(0)
m += [[7, 8]]
m.extend([[1, 1]])
del m[1]
robot.write(str(m), 1)
m[0] = [5, 5]
robot.write(str(m), 1)
while m:
    r = m.pop()
    robot.write(r[0], 1)
robot.write(len(m), 1)
---
points = [[0, 1], [2, 3]]
grid = [[x * y for x in range(3)] for y in range(4)]
zero = [[0] * 3 for i in range(2)]
robot.write(str(grid), 1)
robot.write(str(zero), 1)
names = [["a", "b"], ["c", "d"]]
robot.write(names[1][0] + names[0][1], 1)
robot.write(str(names), 1)
turned = [[grid[i][j] for i in range(4)] for j in range(3)]
robot.write(str(turned), 1)
---
d = {"red": 1, "blue": 2}
d["green"] = 3
d["red"] += 10
robot.write(d["red"], 1)
robot.write(str(d), 1)
for k in d:
    robot.write(k, 2)
for k, v in d.items():
    robot.write(k + str(v), 2)
for v in d.values():
    robot.write(v, 2)
if "blue" in d:
    robot.write("yes", 1)
if "pink" not in d:
    robot.write("no", 1)
robot.write(d.get("pink", 7), 1)
robot.write(d.get("blue", 7), 1)
robot.write(len(d), 1)
del d["blue"]
robot.write(str(d), 1)
x = d.pop("red")
robot.write(x, 1)
robot.write(sum(d.values()), 1)
robot.write(max(d.values()), 1)
robot.write(str(sorted(d.values())), 1)
robot.write(str(list(d.keys())), 1)
d.clear()
robot.write(len(d), 1)
if not d:
    robot.write("empty", 1)
---
count = {}
for c in [3, 1, 3, 3, 1]:
    count[c] = count.get(c, 0) + 1
robot.write(str(count), 1)
squares = {i: i * i for i in range(4)}
robot.write(str(squares), 1)
e = squares.copy()
e[1] = 50
robot.write(squares[1], 1)
robot.write(e[1], 1)
e.update({1: 2, 9: 81})
robot.write(str(e), 1)
f = dict(e)
g = dict(a=1, b=2)
robot.write(str(g), 1)
---
def area(m):
    total = 0
    for row in m:
        total += row[0] * row[1]
    return total
def bump(m):
    m[0][0] += 1
def make(n):
    out = []
    for i in range(n):
        out.append([i, n])
    return out
def look(d, k):
    return d[k] * 2
def setit(d, k):
    d[k] = 5
m = [[1, 2], [3, 4]]
robot.write(area(m), 1)
bump(m)
robot.write(area(m), 1)
g = make(3)
robot.write(str(g), 1)
robot.write(area(make(2)), 1)
robot.write(area([[2, 3]]), 1)
d = {"a": 4}
robot.write(look(d, "a"), 1)
setit(d, "b")
robot.write(str(d), 1)
---
import numpy as np
A = np.array([[4.0, 1, 0], [1, 3, 1], [0, 1, 2]])
b = np.array([1.0, 2, 3])
x = np.linalg.solve(A, b)
for v in x:
    robot.write(round(v, 4), 1)
r = A @ x - b
robot.write(round(r @ r, 4), 1)
B = np.linalg.inv(A)
I = A @ B
for i in range(3):
    for j in range(3):
        robot.write(round(I[i, j], 3) + 0.0, 1)
robot.write(A.T[0][1], 1)
robot.write(A.sum(), 1)
robot.write(np.mean(b), 1)
robot.write(b.max(), 1)
robot.write(np.min(A), 1)
robot.write(A.shape[0], 1)
rows, cols = A.shape
robot.write(rows * 10 + cols, 1)
robot.write(b[1], 1)
b[1] = 7
b += 1
b *= 2
robot.write(b[1], 1)
C = A.copy()
C[0, 0] = 9
C[1][1] = 8
robot.write(A[0, 0] + C[0, 0] + C[1, 1], 1)
D = 2 * A + np.eye(3) / 2 - 1
robot.write(D[0, 0], 1)
robot.write((1 / D)[0, 1], 1)
Z = np.zeros((2, 3))
robot.write(Z.shape[1], 1)
z = np.zeros(4)
robot.write(len(z), 1)
robot.write(len(Z), 1)
---
import numpy as np
def predict(x, P, F, Q):
    x = F @ x
    P = F @ P @ F.T + Q
    return x, P
def update(x, P, H, R, z):
    y = z - H @ x
    S = H @ P @ H.T + R
    K = P @ H.T @ np.linalg.inv(S)
    x = x + K @ y
    P = (np.eye(2) - K @ H) @ P
    return x, P
x = np.array([0.0, 1.0])
P = np.eye(2)
F = np.array([[1, 0.5], [0, 1]])
Q = np.eye(2) * 0.01
H = np.array([[1.0, 0.0]])
R = np.array([[0.1]])
for z in [0.5, 1.1, 1.4]:
    x, P = predict(x, P, F, Q)
    x, P = update(x, P, H, R, np.array([z]))
    robot.write(round(x[0], 3), 1)
    robot.write(round(x[1], 3), 1)
    robot.write(round(P[0, 0], 3), 1)
---
s = [1]
def f(s):
    s = s + [2]
    return s
t = f(s)
robot.write(str(s), 1)
---
import numpy as np
def f(s):
    s = s + 1
    return s
s = np.array([1, 2])
t = f(s)
robot.write(s[0], 1)
---
def f(s):
    s = [[4, 5]]
    return s
s = [[1]]
t = f(s)
robot.write(s[0][0], 1)
---
import numpy as np
def f(x, k):
    for i in range(k):
        x = x * 2
    return x
a = np.array([1, 2])
robot.write(f(a, 3)[1], 1)
b = f(a, 0)
robot.write(b[1] + a[1], 1)
---
def f(m, k):
    if k > 1:
        m = [[k, k]]
    return m[0][0]
q = [[1, 2]]
robot.write(f(q, 1), 1)
robot.write(f(q, 5), 1)
robot.write(q[0][0], 1)
---
m = []
for i in range(3):
    row = [i]
    row.append(i + 1)
    m.append(row)
robot.write(str(m), 1)
r = list(m[1])
r[0] = 9
m[2] = r
robot.write(str(m), 1)
---
import numpy as np
a = np.array([3.0, 4.0])
robot.write(np.linalg.norm(a), 1)
robot.write(np.dot(a, a), 1)
robot.write(a.dot(a), 1)
robot.write(np.sqrt(16), 1)
robot.write(round(np.arctan2(1, 1), 4), 1)
robot.write(round(np.pi, 4), 1)
robot.write(a.size, 1)
robot.write(np.sum(-a), 1)
b = [1.5, 2.5]
c = np.array(b)
b[0] = 9
robot.write(c[0], 1)
M = np.array([[1.0, 2], [3, 4]])
robot.write((M @ a)[1], 1)
robot.write((a @ M)[1], 1)
robot.write((M[0] + M[1])[1], 1)
robot.write(sum(M[1]), 1)
r = M[0].copy()
r[0] = 5
robot.write(M[0][0], 1)
M[1] = np.array([7, 8])
robot.write(M[1, 0], 1)
M[0, 1] += 3
robot.write(M[0, 1], 1)
robot.write((M ** 2)[0, 0], 1)
robot.write((M * M)[1, 1], 1)
for row in M:
    robot.write(row[0], 1)
for v in a:
    robot.write(v, 1)
robot.write(len(M[0]), 1)
u = np.array([x * x for x in range(4)])
robot.write(u[-1], 1)
w = np.array([[x, y] for x, y in zip(b, u)])
robot.write(w[1][1], 1)
Mt = M.T
robot.write(Mt[0][1], 1)
o = np.ones((2, 2)) @ np.ones(2)
robot.write(o[0], 1)
f = np.full(3, 2.5)
robot.write(f.mean(), 1)
---
row = [0] * 3
m = []
for i in range(3):
    m.append(row)
robot.write(m[1][0], 1)
---
import numpy as np
import math
# beacons: position from three angles, Gauss-Newton
beacons = [[0.0, 0.0], [2.0, 0.0], [1.0, 1.7]]
true = [0.8, 0.6, 0.3]
angles = [math.atan2(b[1] - true[1], b[0] - true[0]) - true[2] for b in beacons]
x = np.array([1.0, 0.5, 0.0])
for k in range(6):
    J = np.zeros((3, 3))
    r = np.zeros(3)
    for i, (bx, by) in enumerate(beacons):
        dx = bx - x[0]
        dy = by - x[1]
        q = dx * dx + dy * dy
        J[i, 0] = dy / q
        J[i, 1] = -dx / q
        J[i, 2] = -1
        e = angles[i] - (math.atan2(dy, dx) - x[2])
        r[i] = math.atan2(math.sin(e), math.cos(e))
    x = x + np.linalg.solve(J.T @ J, J.T @ r)
for v in x:
    robot.write(round(v, 3), 1)
---
names = {"red": "B", "blue": "C"}
def show(d):
    for k, v in d.items():
        robot.write(k + "=" + v, 1)
show(names)
names["green"] = "D"
show(names)
text = [["a", "bb"], ["ccc", "d"]]
for a, b in text:
    robot.write(a + b, 1)
text.append(["long word here", ""])
robot.write(text[-1][0], 1)
robot.write(str(text), 1)
robot.write("red" in names, 1)
robot.write(names.get("pink", "none"), 1)
x = names["blue"]
robot.write(x, 1)
---
def total(rows, weights={"a": 2}):
    return len(rows)
robot.write(total([[1, 2], [3, 4]]), 1)
---
import numpy as np
from numpy.linalg import inv
def rotate(v, a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s], [s, c]]) @ v
p = rotate(np.array([1.0, 0.0]), np.pi / 2)
robot.write(round(p[1], 3), 1)
A = inv(np.array([[2.0, 0], [0, 4]]))
robot.write(A[1][1], 1)
def corner(M):
    return M[0, 0]
robot.write(corner(A @ A), 1)
a, b = p
robot.write(round(b, 3), 1)
---
a = [1]
m = [[2, 3], [4, 5]]
a.extend(m[0])
robot.write(str(a), 1)
a = a + m[1]
robot.write(str(a), 1)
a += m[1]
robot.write(str(a), 1)
b = m[0] + [1]
robot.write(str(b), 1)
b = m[0] + m[1]
robot.write(str(b), 1)
b = [0] + m[0] + [9] + m[1]
robot.write(str(b), 1)
b = a[1:3] + m[0]
robot.write(str(b), 1)
b = m[0][1:] + m[0][:1]
robot.write(str(b), 1)
robot.write(sum(m[0] + m[1]), 1)
flat = []
for row in m:
    flat += row
robot.write(str(flat), 1)
flat = []
for i in range(2):
    flat.extend(m[i])
robot.write(str(flat), 1)
b.extend(m.pop())
robot.write(str(b), 1)
m.append([2, 3])
m.append([1, 2])
robot.write(len(m), 1)
m += [[5, 6]]
robot.write(str(m[-1]), 1)
robot.write(str(sorted(m[1] + m[0])), 1)
robot.write(max(m[0] + [7]), 1)
robot.write(str(sorted(m[0]) + m[1]), 1)
---
def f(s):
    a = {s: 0}
    a["z"] = 5
    return a
d = f("a")
robot.write(d["z"], 1)
robot.write(len(d), 1)
def g(d):
    d["q"] = 1
    return d
e = f("b")
robot.write(e["b"], 1)
for q in e:
    robot.write(q, 1)
---
def row(m, i):
    return m[i]
def both(m):
    return m[0] + m[1]
def grow(a, m):
    a.extend(m[1])
m = [[1, 2], [3, 4]]
robot.write(str(row(m, 1)), 1)
robot.write(str(both(m)), 1)
x = [0]
grow(x, m)
robot.write(str(x), 1)
x = x + row(m, 0)
robot.write(str(x), 1)
x.extend(row(m, 0))
robot.write(str(x), 1)
---
a = [5, 1]
a.extend(sorted([3, 2]))
a += sorted(a, reverse=True)
a = a + sorted(a[:2])
robot.write(str(a), 1)
"""

# Lines where the EV3 would do something else than Python, or cannot do it at all: the code, then the program.
REFUSED = r"""
ArrayCopy
import numpy as np
M = np.eye(2)
r = M[0]
r[1] = 5
---
RowLength
m = [[1, 2], [3]]
---
ListName
m = [[1, 2]]
for x in m:
    robot.write(x[0], 1)
for x in m[0]:
    robot.write(x, 1)
---
ListName
x = [[1, 2]]
x, y = x[0]
---
TableTimes
m = [[0] * 3] * 4
m[0][0] = 1
---
TableCopy
m = [[1]]
n = m
---
TableCopy
m = [[1]]
n = m.copy()
---
TableCopy
m = [[1]]
n = list(m)
---
RowCopy
m = [[1, 2], [3, 4]]
r = m[0]
r[0] = 5
robot.write(m[0][0], 1)
---
RowCopy
m = [[1, 2], [3, 4]]
r = m[0]
m[0][0] = 5
robot.write(r[0], 1)
---
RowCopy
row = [1, 2]
m = []
m.append(row)
row[0] = 7
robot.write(m[0][0], 1)
---
RowCopy
row = [0, 0]
m = []
for i in range(3):
    row[0] = i
    m.append(row)
robot.write(m[0][0], 1)
---
RowLoop
m = [[1, 2], [3, 4]]
for row in m:
    row[0] = 5
---
RowCopy
def f(r):
    r[0] = 4
m = [[1, 2], [3, 4]]
f(m[1])
---
TableRow
m = [[1, 2], 3]
---
TableRow
m = [[1, 2]]
m.append(3)
---
ListNested
m = [[[1], [2]], [[3], [4]]]
---
TableIndex
m = [[1, 2]]
robot.write(m[0, 1], 1)
---
SortKey
m = [[1, 2]]
m.sort()
---
TableMethod
m = [[1, 2]]
m.insert(0, [3, 4])
---
ShapeMixed
m = [[1, 2]]
m = {}
---
DictValue
d = {"a": [[1, 2]]}
---
DictMake
d = dict([("a", 1)])
---
DictMethod
d = {}
d.setdefault("a", 1)
---
DictGet
d = {"a": [1]}
x = d.get("a")
---
ArrayCopy
d = {}
e = d
---
ArrayTogether
import numpy as np
a = np.eye(2) + np.zeros(2)
---
ArrayFunction
import numpy as np
a = np.sqrt(np.eye(2))
---
ArrayMethod
import numpy as np
a = np.eye(2)
b = a.std()
---
NoFunction
import numpy as np
a = np.linalg.eig(np.eye(2))
---
NoFunction
import numpy as np
a = np.random.rand()
---
NoFunction
from numpy import linspace
---
Slice
import numpy as np
a = np.eye(3)[:2]
---
Slice
import numpy as np
a = np.eye(3)
b = a[:, 0]
---
NeedImport
a = np.eye(3)
---
ArrayCopy
import numpy as np
a = np.eye(3)
b = a
---
RowCopy
row = [0] * 3
m = []
for i in range(3):
    m.append(row)
m[0][0] = 1
robot.write(m[1][0], 1)
---
GivenBack
def pick(m, i):
    return m[i]
m = [[1, 2], [3, 4]]
r = pick(m, 0)
r.append(3)
---
RowCopy
def pick(m, i):
    return m[i]
m = [[1, 2], [3, 4]]
g = [pick(m, 0)]
m[0][0] = 5
---
StoreFirst
m = [[1, 2], [3, 4]]
m[-1][0] += sum(m.pop())
"""

# What stops the program, on the EV3 and in the simulator.
FAULTS = {
    "m = [[1, 2]]\nx = m[1][0]": "ITEM",
    "m = [[1, 2]]\nx = m[0][2]": "ITEM",
    "m = [[1, 2]]\nm[-2][0] = 1": "ITEM",
    "m = []\nm.pop()": "ITEM",
    "m = [[1, 2]]\nm.append([1])": "SHAPE",
    "m = [[1, 2]]\nm.append([])": "SHAPE",
    "m = [[1, 2]]\nm[0] = [1, 2, 3]": "SHAPE",
    "m = []\nfor i in range(501):\n    m.append([i, i])": "FULL",
    "m = []\nfor i in range(500):\n    m.append([i, i])": "DONE",
    "d = {1: 2}\nx = d[3]": "ITEM",
    "d = {1: 2}\ndel d[3]": "ITEM",
    "d = {1: 2}\nx = d.pop(5)": "ITEM",
    "d = {1: 2}\nd[4] += 1": "ITEM",
    "d = {}\nfor i in range(1001):\n    d[i] = i": "FULL",
    "import numpy as np\na = np.linalg.inv(np.array([[1, 2], [2, 4]]))": "MATH",
    "import numpy as np\na = np.linalg.solve(np.zeros((2, 2)), np.ones(2))": "MATH",
    "import numpy as np\na = np.ones(2) / 0": "MATH",
    "import numpy as np\na = np.ones(2) + np.ones(3)": "SHAPE",
    "import numpy as np\na = np.eye(2) @ np.ones(3)": "SHAPE",
    "import numpy as np\na = np.ones(2) @ np.ones(3)": "SHAPE",
    "import numpy as np\na = np.linalg.solve(np.ones((2, 3)), np.ones(2))": "SHAPE",
    "import numpy as np\na = np.zeros((40, 40))": "FULL",
}

# Random lines: the order of work, and rows that Python shares between two names.
START = """def bump():
    global x
    x += 1
    return x
def grow():
    m.append([x, 8])
    return len(m)
def tweak(v):
    m[0][1] = v
    return v
def put(k):
    d[k] = x
    return k
def renew():
    global m
    m = [[5, 6], [7, 8]]
    return 1
def take(q):
    q[0][0] += 1
    return q[0][0]
def both(e, k):
    e[k] = e.get(k, 0) + 3
    return e[k]
def peek():
    return m[1][0] + len(d)
def rows():
    out = [[x, 1], [2, y]]
    return out
def book():
    return {x: y, 9: 9}
x = 1
y = 2
s = [3, 5, 7]
m = [[1, 2], [3, 4], [5, 6]]
d = {1: 10, 2: 20}
g = [[0, 0]]
"""
END = """robot.write(x, 9)
robot.write(y, 9)
robot.write(str(s), 9)
robot.write(str(m), 9)
robot.write(str(g), 9)
robot.write(str(d), 9)
"""
VALUES = ("x", "y", "2", "m[0][1]", "m[-1][0]", "m[x % 2][y % 2]", "d[1]", "d.get(x, 5)", "len(m)", "len(d)",
    "len(m[0])", "sum(m[1])", "max(s)", "bump()", "grow()", "tweak(6)", "put(3)", "put(x)", "renew()", "take(m)",
    "both(d, 1)", "peek()", "sum(d.values())", "m.pop()[0]", "d.pop(1)", "m[bump() % 2][0]", "d[bump()]",
    "(1 if x in d else 0)", "(1 if 3 in m[1] else 0)")
PAIRS = ("{} + {}", "{} * 2 - {}", "max({}, {})", "({} if y else {})", "m[({} + {}) % 2][1]", "d.get({}, {})",
    "(1 if {} < {} else 0)")
LINES = ("x = {}", "x += {}", "m[{} % 2][1] = {}", "m[{} % 2][{} % 2] += {}", "m[{} % 2][0] //= {}", "d[{}] %= {}", "m[0] = [{}, {}]", "m.append([{}, {}])",
    "m += [[{}, {}]]", "m.extend([[{}, 1], [2, {}]])", "d[{}] = {}", "d[1] += {}", "d[{} % 2 + 1] -= {}",
    "del d[{} % 2 + 1]", "del m[{} % 2]", "m.pop({} % 2)", "y = m.pop({} % 2)[1]", "y = d.pop({} % 2 + 1)",
    "s = m[{} % 2].copy()", "s = m[{} % 2]", "m[1] = s", "m.append(s)", "g = [[{}, i] for i in range({} % 3)]",
    "g = [[a, b] for b, a in m]", "g = m + [[{}, 1]]", "m = m + [[{}, {}]]", "m = [[{}, {}]]",
    "m = [r.copy() for r in m]", "m = [list(r) for r in m]", "d = {{{}: {}, 7: {}}}", "d = {{k: k + {} for k in s}}",
    "d = {{b: a for a, b in m}}", "d.update({{{}: {}}})", "m = rows()", "d = book()", "g = rows()",
    "x, y = m[{} % 2]", "x, y = {}, {}", "for a, b in m:\n    robot.write(a * 10 + b, 1)",
    "for r in m:\n    robot.write(sum(r) + {}, 1)", "for i, r in enumerate(m):\n    robot.write(r[i % 2] + i, 1)",
    "for k in d:\n    robot.write(k, 1)", "for k, v in d.items():\n    robot.write(k * v, 1)",
    "for r in m:\n    r[0] = 1", "for i in range(len(m)):\n    m[i][0] = {}",
    "for k, v in d.items():\n    s.append(v)\n    x += k", "robot.write({}, 1)", "robot.write(str(m[{} % 2]), 1)",
    "robot.write(f'{{m}} {{{}}}', 1)", "if {} in d:\n    robot.write(1, 1)",
    "if m[{} % 2] and d:\n    robot.write(1, 1)", "while len(m) > 1:\n    m.pop()", "d.clear()\nd[{}] = 1",
    "s = sorted(d)", "s = sorted(m[0]) + s", "s = [a + b for a, b in m]", "s = [r[0] for r in m if r[1] > {}]",
    "x = sum([a * b for a, b in m])", "m[0], m[1] = m[1], m[0]", "m[0][0], m[0][1] = m[0][1], m[0][0]", "take(m)",
    "take(rows())", "both(d, {})", "s = list(d.values())", "x = max(d.values()) + {}",
    "for (a, b), c in zip(m, s):\n    robot.write(a + b * c, 1)",
    "s += m[{} % 2]", "s = s + sorted(m[{} % 2])", "s = [{}] + m[{} % 2] + [{}]")
ROWS_START = """def tweak(q):
    q[0][1] += 1
    return 0
def poke():
    m[0][0] += 5
    return 1
def part(q):
    q[0] = 9
    return 2
def low(q):
    return min(q)
def last(q):
    return q[-1]
def pick(q, j):
    return q[j]
m = [[1, 2], [3, 4], [5, 6]]
g = [[7, 8]]
r = [0, 1]
i = 1
"""
ROWS_END = """robot.write(str(m), 9)
robot.write(str(g), 9)
robot.write(str(r), 9)
robot.write(i, 9)
"""
ROWS = ("r = m[0]", "r = m[i]", "r = list(m[0])", "r = m[1].copy()", "r = g[-1]", "r = [i, 4]", "r[0] = 6",
    "r[1] += 2", "r.append(3)\nr.pop()", "m[0][0] = 8", "m[i][1] += 1", "g[0][0] = i", "m.append(r)", "m[0] = r",
    "m[1] = m[0]", "m[1] = list(m[2])", "m.append(m[0])", "g.append(m[-1])", "m = [[1, i], [2, 2]]",
    "m = [r, [5, 5]]", "m = [r]\nm.append([1, 1])", "g = [r, r]", "g = [m[0], [1, 2]]", "g = [m[0].copy()]",
    "g = [q for q in m]", "g = [list(q) for q in m]", "g = [q[::-1] for q in m]", "r = m.pop()\nm.append([0, 0])",
    "g.append(m.pop(0))\nm.append([3, 3])", "i = tweak(m)", "i = poke()", "i = part(r) % 2", "i = part(m[1]) % 2",
    "i = low(m[1]) % 2", "i = last(r) % 2", "robot.write(str(r), 1)", "robot.write(m[0][0], 1)",
    "for q in m:\n    r = q", "for q in m:\n    robot.write(q[0], 1)\n    m[0][0] += 1",
    "for q in m:\n    robot.write(q[0], 1)\n    m[2][0] += 1", "for q in m:\n    r[0] = q[1]",
    "for q in g:\n    q[0] = 1", "for a, b in m:\n    m[2][1] = a",
    "for j in range(2):\n    r = m[j]\n    robot.write(r[1], 1)",
    "for j in range(2):\n    robot.write(r[1], 1)\n    r = m[j]\n    m[j][1] = 4", "if i:\n    r = m[1]",
    "if i:\n    r = [2, 2]\nelse:\n    r = [3, 3]", "g[0], r = [4, 4], [5, 5]", "m[0], r = r, m[0]",
    "r, q = m[0], m[1]\nq[0] = 3", "r = m[0] if i else g[0]", "r = r + []", "r = sorted(m[1])", "g = m[:1]",
    "r, i = [m[0][0], 1], 0", "m.reverse()", "g[0] = g[0]", "m += [r]", "m.extend([r])", "m = m + [r]",
    "r = pick(m, 0)", "r = pick(g, 0)", "m.append(pick(g, 0))", "r += m[0]", "r = r + m[1]", "r.extend(m[i])",
    "r += pick(m, 1)", "r += sorted(m[0])", "r.extend(sorted(m[1]))", "r = sorted(m[0]) + sorted(m[1])")


def compiled(source):
    """What the compiled file writes on the screen, and how it ends."""
    lines = []
    _, status, _ = execute(NativeLesson(Lesson.from_python(source).program).compile(), shown=lines)
    return lines, Result(status)


def runs(source):
    """What Python shows, or None if the program stops there or would never end."""
    limit = source.replace("def grow():\n", "def grow():\n    robot.tick()\n")
    try:
        return python(limit)
    except (IndexError, KeyError, ValueError, TypeError, RuntimeError, ZeroDivisionError):
        return None


class Tables(TestCase):
    def test_programs(self):
        for source in SAME.strip("\n").split("\n---\n"):
            if "numpy" in source and numpy is None:
                continue
            with self.subTest(source=source):
                expected = python(source + "\n")
                self.assertEqual(shown(source + "\n"), expected)
                self.assertEqual(compiled(source + "\n"), (expected, Result.DONE))

    def test_refusals(self):
        for case in REFUSED.strip("\n").split("\n---\n"):
            code, source = case.split("\n", 1)
            with self.subTest(source=source), self.assertRaises(Refusal) as found:
                from_python(source + "\n")
            self.assertEqual(found.exception.code, code)

    def test_faults(self):
        for source, name in FAULTS.items():
            with self.subTest(source=source):
                self.assertEqual(compiled(source)[1].name, name)
                if name == "DONE":
                    shown(source)
                else:
                    self.assertRaises((ValueError, ArithmeticError), shown, source)

    def compare(self, sources, codes, every=12):
        """Python and the simulator, and now and then the compiled file."""
        kept = 0
        for source in sources:
            expected = runs(source)
            if expected is None:
                continue
            try:
                found = shown(source)
            except Refusal as error:
                self.assertIn(error.code, codes, source)
                continue
            except ValueError as error:         # Python has rows of any length
                self.assertIn("same number", str(error), source)
                continue
            kept += 1
            with self.subTest(source=source):
                self.assertEqual(found, expected)
                if kept % every == 0:
                    self.assertEqual(compiled(source), (expected, Result.DONE))
        return kept

    def test_order(self):
        chance = random.Random(1)

        def value(deep=True):
            if not deep or chance.random() > .35:
                return chance.choice(VALUES)
            pair = chance.choice(PAIRS)
            return pair.format(*(value(False) for _ in range(pair.count("{}"))))

        def line():
            return chance.choice(LINES).format(*(value() for _ in range(5)))

        kept = self.compare((START + "\n".join(line() for _ in range(chance.randint(1, 2))) + "\n" + END
                             for _ in range(3000 // PART)),
                            ("StoreFirst", "TableCopy", "RowLoop", "RowCopy", "LoopResize", "ListUse", "OneName"))
        self.assertGreater(kept, 1000 // PART)

    def test_shared_rows(self):
        chance = random.Random(2)
        kept = self.compare((ROWS_START + "\n".join(chance.choices(ROWS, k=chance.randint(2, 6))) + "\n" + ROWS_END
                             for _ in range(5000 // PART)),
                            ("RowCopy", "RowLoop", "ListName", "TableMethod", "ListCopy", "OneName", "Slice", "GivenBack"), 25)
        self.assertGreater(kept, 800 // PART)


@skipUnless(numpy, "numpy is not installed")
class Matrices(TestCase):
    @staticmethod
    def program(chance):
        """Random work with matrices and vectors whose sizes fit."""
        n, k = chance.randint(1, 4), chance.randint(1, 4)
        sizes = {"A": (n, n), "B": (n, k), "C": (n, n), "u": (n,), "v": (n,), "w": (k,)}

        def numbers(count):
            return "[" + ", ".join(str(round(chance.uniform(-9, 9), 1)) for _ in range(count)) + "]"

        def expression(size, depth=2):
            fitting = [name for name, other in sizes.items() if other == size]
            kinds = ["pair", "pair", "scaled", "product", "product", "minus"]
            kinds += ["turned"] * (len(size) == 2) + ["solved"] * (size[0] == n)
            rows = [name for name, other in sizes.items() if len(other) == 2 and other[1:] == size]
            kind = chance.choice(kinds + ["row"] * bool(rows)) if depth else "name"
            again, m, sign = depth - 1, chance.choice((n, k)), chance.choice("+-*")
            if kind == "pair":
                return f"({expression(size, again)} {sign} {expression(size, again)})"
            if kind == "scaled":
                number = chance.choice(("2", "0.5", "s", "-1.5", "u[0]", "A[0, 0]", "len(u)"))
                return chance.choice(("({0} {1} {2})", "({2} {1} {0})", "({2} / 4)")).format(
                    number, sign, expression(size, again))
            if kind == "product" and len(size) == 2:
                return f"({expression((size[0], m), again)} @ {expression((m, size[1]), again)})"
            if kind == "product":
                return chance.choice((f"({expression((size[0], m), again)} @ {expression((m,), again)})",
                                      f"({expression((m,), again)} @ {expression((m, size[0]), again)})"))
            if kind == "minus":
                return f"(-{expression(size, again)})"
            if kind == "turned":
                return f"{expression(size[::-1], again)}.T"
            if kind == "solved":
                return "np.linalg.inv(A)" if size == (n, n) and chance.random() < .5 else (
                    f"np.linalg.solve(A, {expression(size, again)})")
            if kind == "row":
                return f"{chance.choice(rows)}[{chance.choice(('0', '-1', 'i'))}]"
            return chance.choice(fitting) if fitting else f"np.ones({size if len(size) > 1 else size[0]})"

        lines = ["import numpy as np", "s = 1.5", "i = 0"]
        for name, size in sizes.items():
            rows = numbers(n) if len(size) == 1 and name != "w" else numbers(k) if name == "w" else (
                "[" + ", ".join(numbers(size[1]) for _ in range(n)) + "]")
            lines.append(f"{name} = np.array({rows})" + f" + 20 * np.eye({n})" * (name == "A"))
        for _ in range(chance.randint(2, 5)):
            name = chance.choice("BCuvw")
            size, kind = sizes[name], chance.random()
            if kind < .6:
                lines.append(f"{name} = {expression(size)}")
            elif kind < .75:
                lines.append(f"{name} {chance.choice(('+=', '-=', '*='))} {expression(size, 1)}")
            elif len(size) == 1:
                lines.append(f"{name}[-1] = {chance.choice(('s', 'u @ v', 'np.sum(A)', 'np.max(v)', 'w.mean()'))}")
            elif kind < .85:
                lines.append(f"{name}[{chance.randrange(n)}] = {expression(size[1:], 1)}")
            else:
                lines.append(f"{name}[{chance.randrange(n)}, {chance.randrange(size[1])}] "
                             f"{chance.choice(('=', '+=', '*='))} {chance.choice(('s', '3', 'u[0]', 'v @ v'))}")
            lines.append(f"{name} = {name} * 0.01")
        for name, size in sizes.items():
            lines.append(f"for y in {name}:\n    robot.write(y, 1)" if len(size) == 1 else
                         f"for x in {name}:\n    for y in x:\n        robot.write(y, 1)")
        return "\n".join(lines) + "\n"

    def test_random(self):
        """The EV3 has about seven digits. A test machine with numbers of that size does the work, too."""
        chance, kept = random.Random(3), 0
        for _ in range(500 // PART):
            source = self.program(chance)
            expected = [float(x) for x in python(source)]
            try:
                found = shown(source)
            except Refusal as error:
                self.assertEqual(error.code, "ArrayCopy", source)
                continue
            kept += 1
            with self.subTest(source=source):
                for lines in (found, compiled(source)[0]):
                    self.assertEqual(len(lines), len(expected))
                    for x, y in zip(lines, expected):
                        self.assertAlmostEqual(float(x), y, delta=2e-3 * max(1, abs(y)))
        self.assertGreater(kept, 300 // PART)


if __name__ == "__main__":
    main()
