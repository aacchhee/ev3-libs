"""Sets, dictionaries of lists, letters and None: Python, the simulator and the compiled file show the same."""

import random
import re
from unittest import TestCase, main

from ev3libs import from_python
from ev3libs.reader import Refusal
from outcomes import Result
from tests.test_order import python, shown
from tests.test_tables import compiled

PART = 1 if __name__ == "__main__" else 6        # python -m tests.test_sets goes through all of them

# Programs that show the same in Python.
SAME = r"""
s = {3, 1, 2, 3}
robot.write(len(s), 1)
s.add(5)
s.add(3)
robot.write(5 in s, 1)
robot.write(9 not in s, 1)
s.discard(1)
s.discard(77)
s.remove(2)
for x in sorted(s):
    robot.write(x, 1)
---
a = {1, 2, 3, 4}
b = {3, 4, 5}
c = a & b
d = a | b
e = a - b
f = a ^ b
for x in sorted(c):
    robot.write(x, 1)
for x in sorted(d):
    robot.write(x, 1)
for x in sorted(e):
    robot.write(x, 1)
for x in sorted(f):
    robot.write(x, 1)
---
a = set()
for i in range(10):
    a.add(i * i % 7)
robot.write(len(a), 1)
robot.write(sum(a), 1)
robot.write(min(a), 1)
robot.write(max(a), 1)
if a:
    robot.write("some", 1)
b = {x * 2 for x in range(5) if x != 3}
robot.write(sorted(b)[2], 1)
robot.write(b <= {0, 2, 4, 6, 8}, 1)
robot.write({0, 2} < b, 1)
robot.write({2, 0, 4, 8} == b, 1)
robot.write(b != a, 1)
robot.write(b.issubset(a), 1)
---
a = {"red", "blue"}
b = {"blue", "green"}
robot.write("red" in a & b, 1)
robot.write(len(a | b), 1)
a |= b
robot.write(len(a), 1)
a &= {"blue", "red"}
robot.write(len(a), 1)
a -= {"red"}
robot.write(len(a), 1)
a.update(["x", "y"])
robot.write(len(a), 1)
---
g = {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}
seen = {"A"}
queue = ["A"]
while queue:
    n = queue.pop(0)
    robot.write(n, 1)
    for m in g[n]:
        if m not in seen:
            seen.add(m)
            queue.append(m)
---
from collections import deque
g = {1: [2, 3], 2: [4], 3: [4, 5], 4: [6], 5: [6], 6: []}
dist = {1: 0}
q = deque([1])
while q:
    v = q.popleft()
    for w in g[v]:
        if w not in dist:
            dist[w] = dist[v] + 1
            q.append(w)
for v in g:
    robot.write(dist[v], 1)
stack = deque()
stack.append(1)
seen = set()
while stack:
    v = stack.pop()
    if v in seen:
        continue
    seen.add(v)
    robot.write(v, 1)
    for w in g[v]:
        stack.append(w)
---
g = {}
for a, b in [(1, 2), (1, 3), (2, 3), (3, 4)]:
    if a not in g:
        g[a] = []
    if b not in g:
        g[b] = []
    g[a].append(b)
    g[b].append(a)
robot.write(len(g), 1)
for k in sorted(g):
    robot.write(len(g[k]), 1)
    for x in g[k]:
        robot.write(x, 1)
for k, row in g.items():
    robot.write(k, 1)
    robot.write(sum(row), 1)
    robot.write(row[0], 1)
---
a = [3, 5, 8]
robot.write(any(x > 7 for x in a), 1)
robot.write(all(x > 7 for x in a), 1)
robot.write(any(x > 9 for x in a), 1)
robot.write(all(x > 2 for x in a), 1)
robot.write(any([]), 1)
robot.write(all([]), 1)
robot.write(any([0, 0, 1]), 1)
if all(p in (True, False) for p in [True, False]) and any(a):
    robot.write("yes", 1)
for p in [True, False]:
    for q in [True, False]:
        robot.write((not (p and q)) == ((not p) or (not q)), 1)
---
import math
robot.write(math.gcd(12, 18), 1)
robot.write(math.gcd(0, 5), 1)
robot.write(math.gcd(-12, 18), 1)
robot.write(math.gcd(12, 18, 27), 1)
robot.write(pow(3, 200, 1000), 1)
robot.write(pow(7, 65537, 16000001), 1)
robot.write(pow(3, -1, 7), 1)
n = 561
robot.write(all(pow(a, n - 1, n) == 1 for a in range(2, 50) if math.gcd(a, n) == 1), 1)
---
cities = {"A": 5, "B": 2, "C": 9}
robot.write(min(cities, key=cities.get), 1)
robot.write(max(cities, key=lambda k: cities[k]), 1)
p = [4, -7, 2]
robot.write(min(p, key=abs), 1)
robot.write(max(p, key=lambda x: x * x), 1)
robot.write(min([1, 2, 3, 4], key=lambda i: (i - 3) ** 2), 1)
target = 6
robot.write(min(p, key=lambda x: abs(x - target)), 1)
---
x = None
robot.write(x is None, 1)
robot.write(x == None, 1)
x = 5
robot.write(x is not None, 1)
robot.write(x, 1)
def find(a, v):
    for i in range(len(a)):
        if a[i] == v:
            return i
    return None
r = find([4, 5, 6], 6)
robot.write(r, 1)
r = find([4, 5, 6], 7)
robot.write(r, 1)
if r is None:
    robot.write("no", 1)
prev = {"A": None, "B": "A", "C": "B"}
n = "C"
while n is not None:
    robot.write(n, 1)
    n = prev[n]
---
robot.write(12 & 10, 1)
robot.write(12 | 10, 1)
robot.write(12 ^ 10, 1)
robot.write(1 << 10, 1)
robot.write(1000 >> 3, 1)
robot.write(~5, 1)
robot.write(-5 & 255, 1)
a = 6
a ^= 3
robot.write(a, 1)
a <<= 2
robot.write(a, 1)
a |= 1
robot.write(a, 1)
for i in range(4):
    robot.write(sum([i >> b & 1 for b in range(2)]), 1)
robot.write(True & False, 1)
robot.write(True ^ True, 1)
---
s = "hello"
robot.write(s[1], 1)
robot.write(s[-1], 1)
robot.write(s[1:3], 1)
robot.write(s[:2], 1)
robot.write(s[2:], 1)
robot.write(len(s), 1)
for c in s:
    robot.write(c, 1)
for i, c in enumerate(s):
    if c in ["a", "e", "i", "o", "u"]:
        robot.write(i, 1)
t = ""
for c in s:
    t = c + t
robot.write(t, 1)
---
a = "10,20,30".split(",")
robot.write(len(a), 1)
robot.write(a[1], 1)
w = "the quick  brown fox".split()
for x in w:
    robot.write(x, 1)
robot.write(w[1][0], 1)
q, b = "x y".split()
robot.write(b, 1)
---
def f(s, g, k):
    t = 0
    for x in s:
        t += x
    for y in g[k]:
        t += y
    return t
robot.write(f({1, 2}, {"a": [5], "b": [6, 7]}, "b"), 1)
def count(word, letter):
    n = 0
    for c in word:
        if c == letter:
            n += 1
    return n
robot.write(count("banana", "a"), 1)
---
assert 1 + 1 == 2
assert 2 > 1, "math"
robot.write("ok", 1)
---
from collections import deque
d = deque([1, 2, 3])
d.append(4)
d.appendleft(0)
robot.write(len(d), 1)
robot.write(d.pop(), 1)
robot.write(d.popleft(), 1)
robot.write(d[0], 1)
robot.write(d[-1], 1)
---
g = {"a": [1], "b": []}
g["c"] = [7, 8]
g["a"] += [2, 3]
del g["b"]
g["a"][0] = 9
robot.write(g["a"][0] + g["a"][-1], 1)
robot.write(len(g), 1)
robot.write("b" in g, 1)
robot.write(3 in g["a"], 1)
g["a"].remove(2)
g["a"].sort()
x = g["a"].pop()
robot.write(x, 1)
robot.write(g.get("z", [5])[0], 1)
r = g.get("z", [])
robot.write(len(r), 1)
if g["a"]:
    robot.write(len(g["a"]), 1)
robot.write(max(g["c"]), 1)
robot.write(sum(g["c"]), 1)
---
g = {"a": [1, 2]}
r = list(g["a"])
r.append(3)
robot.write(len(g["a"]), 1)
robot.write(len(r), 1)
---
def add(g, a, b):
    if a not in g:
        g[a] = []
    g[a].append(b)
g = {}
add(g, 1, 2)
add(g, 1, 3)
add(g, 2, 3)
robot.write(g[1][1], 1)
robot.write(len(g), 1)
def degree(g, v):
    return len(g[v])
robot.write(degree(g, 1) + degree(g, 2), 1)
def degrees(g):
    d = {}
    for v in g:
        d[v] = len(g[v])
    return d
d = degrees(g)
robot.write(d[1], 1)
---
def make(n):
    g = {}
    for i in range(n):
        g[i] = [j for j in range(n) if j != i]
    return g
g = make(4)
robot.write(g[2], 1)
robot.write(g, 1)
h = {k: [x + 1 for x in g[k]] for k in g}
robot.write(h[3], 1)
h[3] = list(g[0])
robot.write(h, 1)
g[2] = g[2] + [9]
g[2].insert(1, 7)
g[2].reverse()
robot.write(g[2], 1)
for i, x in enumerate(g[2]):
    robot.write(i * x, 1)
g[2].extend([1, 2])
g[2].extend(g[1])
robot.write(g, 1)
g[2].clear()
robot.write(not g[2], 1)
del g[2]
robot.write(list(g.keys()), 1)
g.clear()
robot.write(len(g), 1)
---
def bfs(g, s):
    dist = {s: 0}
    q = [s]
    while q:
        u = q.pop(0)
        for v in g[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                q.append(v)
    return dist
g = {"A": ["B", "C"], "B": ["A", "D"], "C": ["A", "D"], "D": ["B", "C", "E"], "E": ["D"]}
d = bfs(g, "A")
for k in d:
    robot.write(f"{k} {d[k]}", 1)
def path(g, a, b):
    prev = {a: None}
    q = [a]
    while q:
        u = q.pop(0)
        if u == b:
            break
        for v in g[u]:
            if v not in prev:
                prev[v] = u
                q.append(v)
    p = []
    while b is not None:
        p.append(b)
        b = prev[b]
    p.reverse()
    return p
for x in path(g, "A", "E"):
    robot.write(x, 1)
---
s = {1, 2}
t = s.copy()
t.add(3)
robot.write(len(s), 1)
s = s | t
robot.write(len(s), 1)
robot.write(s, 1)
robot.write(s == t and len(s) == 3, 1)
if not s - t:
    robot.write("none", 1)
robot.write(len(set([1, 1, 2])), 1)
robot.write(len(set("hello")), 1)
u = set(range(5))
robot.write(len(u - {0, 1}), 1)
robot.write(3 in {1, 2, 3}, 1)
robot.write({1, 2} <= {1, 2, 3}, 1)
robot.write({1} & {2} == set(), 1)
s.clear()
robot.write(len(s), 1)
---
def subsets(n):
    c = 0
    for m in range(2 ** n):
        s = {i for i in range(n) if m & (1 << i)}
        if len(s) == 2:
            c += 1
    return c
robot.write(subsets(5), 1)
A = {1, 2, 3}
B = {3, 4}
for a in sorted(A):
    for b in sorted(B):
        robot.write(a == 3 and b == 3, 1)
---
def prime(n):
    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))
robot.write([p for p in range(30) if prime(p)], 1)
P = {p for p in range(2, 30) if all(p % d != 0 for d in range(2, p))}
robot.write(sorted(P), 1)
---
import math
def phi(n):
    return sum(1 for k in range(1, n + 1) if math.gcd(k, n) == 1)
robot.write(phi(12), 1)
robot.write(phi(13), 1)
units = {k for k in range(1, 12) if math.gcd(k, 12) == 1}
robot.write(sorted(units), 1)
def inv(a, n):
    for b in range(n):
        if a * b % n == 1:
            return b
    return None
for a in range(4):
    b = inv(a, 6)
    if b == None:
        robot.write("none", 1)
    else:
        robot.write(b, 1)
---
text = "attack at dawn"
letters = "abcdefghijklmnopqrstuvwxyz"
out = ""
for c in text:
    found = False
    for i in range(26):
        if letters[i] == c:
            out = out + letters[(i + 3) % 26]
            found = True
    if not found:
        out += c
robot.write(out, 1)
abc = list(letters)
robot.write(abc.index("k"), 1)
counts = {}
for c in text:
    counts[c] = counts.get(c, 0) + 1
robot.write(counts["a"], 1)
robot.write(max(counts, key=counts.get), 1)
words = text.split(" ")
robot.write(max(words, key=len), 1)
robot.write(len(words), 1)
robot.write(words[-1][-1], 1)
robot.write("a-b--c".split("--"), 1)
robot.write("".split(), 1)
robot.write(len("".split(",")), 1)
robot.write([w[0] for w in words], 1)
---
i = 0
a = [1, 2, 3]
while i < len(a) and a[i] != 3:
    i += 1
robot.write(i, 1)
b = []
if b and b[0] == 1:
    robot.write("bad", 1)
robot.write(len(b) > 0 and b[0] > 0, 1)
x = b[0] if b else -1
robot.write(x, 1)
g = {"a": []}
if g["a"] and g["a"][0] == 1:
    robot.write("bad", 1)
if "z" in g and g["z"][0] == 1:
    robot.write("bad", 1)
while any(v < 5 for v in a):
    a = [v + 1 for v in a]
robot.write(a, 1)
---
truth = [True, False]
for p in truth:
    for q in truth:
        robot.write((not p or q) == (p <= q), 1)
robot.write(all((p and q) == (q and p) for p in truth for q in truth), 1)
robot.write(any(a * a + b * b == 25 for a in range(1, 5) for b in range(1, 5)), 1)
---
def nothing(x):
    if x > 0:
        return x
robot.write(nothing(1), 1)
robot.write(nothing(0), 1)
r = nothing(-3)
robot.write(r is None, 1)
best = None
for x in [4, 9, 2]:
    if best is None or x > best:
        best = x
robot.write(best, 1)
a = [None] * 3
a[1] = 5
robot.write(a, 1)
robot.write(a.count(None), 1)
robot.write(None in a, 1)
d = {"x": None}
robot.write(d["x"] is None, 1)
robot.write(d.get("y") is None, 1)
robot.write(not best, 1)
v = None
if not v:
    robot.write("empty", 1)
---
stack = [1]
g = {1: [2, 3], 2: [4], 3: [], 4: []}
seen = set()
order = []
while stack:
    v = stack.pop()
    if v not in seen:
        seen.add(v)
        order.append(v)
        for w in reversed(g[v]):
            stack.append(w)
robot.write(order, 1)
def edges(g):
    return sum(len(g[v]) for v in g)
robot.write(edges(g), 1)
robot.write(max(g, key=lambda v: len(g[v])), 1)
robot.write(sum(len(r) for r in g.values()), 1)
---
p = []
b = "E"
while b is not None:
    p.append(b)
    b = None
for x in p:
    robot.write(x, 1)
---
prev = {"A": None, "B": "A"}
b = "B"
b = prev[b]
robot.write(b, 1)
b = prev[b]
robot.write(b, 1)
---
p = [None, "ab"]
p.reverse()
for x in p:
    robot.write(x, 1)
---
p = ["d", "ab", "c"]
p.reverse()
for x in p:
    robot.write(x, 1)
---
a = []
for i in range(12):
    a.append("ab")
for x in a:
    robot.write(x, 1)
---
a = ["a", "b", "c", "d", "e", "f", "g", "h", "i", "j"]
robot.write(a[9], 1)
---
import math
for n in [1, 2, 7, 1000, 46340, 46341, 65537, 9999991, 16777215, 16777216]:
    robot.write(pow(123456, 98765, n), 1)
    robot.write(pow(n - 1, 3, n), 1)
    robot.write(pow(-7, 5, n), 1)
robot.write(pow(3, -5, 9999991), 1)
robot.write(pow(10, 0, 7), 1)
robot.write(math.gcd(16777216, 1234560), 1)
robot.write(math.gcd(0, 0), 1)
robot.write((-8) & 5, 1)
robot.write(-8 | 5, 1)
robot.write(-8 ^ 5, 1)
robot.write(-9 >> 1, 1)
robot.write(65535 & 4660, 1)
robot.write(3 << 20, 1)
---
s = "The quick brown fox jumps over it"
robot.write(s[len(s) - 1], 1)
robot.write(s[-33], 1)
robot.write(s[4:9], 1)
robot.write(s[-6:-2], 1)
robot.write(s[5:3], 1)
robot.write(s[30:99], 1)
robot.write(s[-2:], 1)
robot.write(s[:-20], 1)
n = 0
for c in s:
    n += c == "o"
robot.write(n, 1)
robot.write(s == s[:], 1)
---
g = {}
for a, b in [(1, 2), (1, 3), (2, 3)]:
    g[a] = g.get(a, [])
    g[a].append(b)
robot.write(g, 1)
---
g = {}
for a, b in [(1, 2), (1, 3), (2, 3)]:
    g[a] = g.get(a, []) + [b]
robot.write(g, 1)
---
def grow(s, x):
    s.add(x)
    s.discard(1)
def big(s):
    return {v for v in s if v > 2}
def both(g, k):
    g[k].append(9)
    return g[k][0]
def word(w):
    return w[0] + w[-1]
def split(w):
    a, b = w.split("-")
    return b
s = {1, 2, 3}
grow(s, 7)
robot.write(sorted(s), 1)
robot.write(sorted(big(s)), 1)
robot.write(len(big(s) | {1}), 1)
g = {1: [4], 2: []}
robot.write(both(g, 1), 1)
robot.write(g, 1)
robot.write(word("hello"), 1)
robot.write(split("a-bc"), 1)
robot.write(word("x-y")[1], 1)
---
from collections import deque
import random
q = deque()
for i in range(3):
    q.append(i)
while len(q) > 0:
    robot.write(q.popleft(), 1)
q = deque(range(4))
q.appendleft(9)
robot.write(len(q), 1)
robot.write(sum(q), 1)
for x in q:
    robot.write(x, 1)
---
import random
random.seed(1)
t = 0
v = 0
for i in range(300):
    x = random.gauss(10, 2)
    t += x
    v += (x - 10) ** 2
robot.write(9 < t / 300 < 11, 1)
robot.write(2 < v / 300 < 6, 1)
---
robot.write([a * b for a in [1, 2] for b in [3, 4] if a != b], 1)
robot.write(sorted({a + b for a in range(3) for b in range(a)}), 1)
robot.write(sum(a * b for a in range(4) for b in range(4)), 1)
robot.write(any(a * b == 6 for a in range(4) for b in range(4) if a > b), 1)
def pyth(n):
    return [a for a in range(1, n) for b in range(a, n) for c in range(b, n) if a * a + b * b == c * c]
robot.write(pyth(14), 1)
truth = [True, False]
robot.write(all((not (p and q)) == (not p or not q) for p in truth for q in truth), 1)
---
words = "to be or not to be".split()
count = {}
for w in words:
    if w in count:
        count[w] += 1
    else:
        count[w] = 1
for w in count:
    robot.write(f"{w}: {count[w]}", 1)
groups = {}
for w in words:
    k = w[0]
    if k not in groups:
        groups[k] = []
    groups[k].append(w)
robot.write(groups, 1)
robot.write(len(set(words)), 1)
robot.write(max(words, key=len), 1)
robot.write(min(count, key=lambda w: count[w]), 1)
---
def check(g, start):
    colour = {start: 0}
    q = [start]
    while q:
        v = q.pop(0)
        for w in g[v]:
            if w not in colour:
                colour[w] = 1 - colour[v]
                q.append(w)
            elif colour[w] == colour[v]:
                return False
    return True
robot.write(check({1: [2, 4], 2: [1, 3], 3: [2, 4], 4: [1, 3]}, 1), 1)
robot.write(check({1: [2, 3], 2: [1, 3], 3: [1, 2]}, 1), 1)
def dijkstra(g, a):
    dist = {a: 0}
    done = set()
    while len(done) < len(g):
        v = min([x for x in dist if x not in done], key=lambda x: dist[x])
        done.add(v)
        for i in range(0, len(g[v]), 2):
            w = g[v][i]
            d = dist[v] + g[v][i + 1]
            if w not in dist or d < dist[w]:
                dist[w] = d
    return dist
d = dijkstra({1: [2, 1, 3, 4], 2: [3, 2], 3: []}, 1)
robot.write(d, 1)
---
g = {"a": [1, 2]}
g["a"][0] += 1
i = 1
k = "a"
g[k][i] *= 7
g[k][i] -= g["a"][0]
robot.write(g, 1)
def f(g, k):
    for i in range(2):
        g[k][i] += i
f(g, "a")
robot.write(g, 1)
"""

# What the reader refuses, and why.
REFUSED = r"""
RowCopy
g = {"a": [1, 2]}
r = g["a"]
r.append(3)
robot.write(len(g["a"]))
---
RowCopy
g = {"a": [1, 2]}
r = [5]
g["b"] = r
r.append(3)
robot.write(len(g["b"]))
---
RowCopy
g = {"a": [1, 2]}
g["b"] = g["a"]
g["b"].append(3)
robot.write(len(g["a"]))
---
RowCopy
def f(r):
    r.append(1)
g = {"a": [1, 2]}
f(g["a"])
---
ArrayCopy
s = {1, 2}
t = s
t.add(3)
robot.write(len(s))
---
SetMethod
s = {1, 2}
robot.write(s[0])
---
ListUse
s = {1, 2} + {3}
---
ListUse
s = {1, 2}
robot.write({3} == s * s)
---
SetItem
s = {(1, 2), (3, 4)}
---
SetMethod
s = {1, 2}
s = set(s[0:1])
---
SetMake
s = {1, 2}
t = s.copy(1)
---
Inputs
s = set("ab", 2)
---
SetMethod
s = {1, 2}
s.append(3)
---
SetTogether
s = {1, 2}
s |= [3]
---
SetTogether
s = {1, 2} & [2]
---
DictValue
d = {"a": {1, 2}}
---
DictValue
d = {"a": {"b": 1}}
---
DictValue
d = {"a": [1], "b": 2}
---
DictValue
d = {"a": [1]}
d["b"] = 5
---
DictCopy
d = {"a": [1]}
e = dict(d)
---
DictCopy
d = {"a": [1]}
e = d.copy()
---
ArrayCopy
d = {"a": [1]}
e = d
e["b"] = [2]
---
Inputs
from collections import deque
q = deque([1], maxlen=3)
---
SortKey
a = sorted([3, 1], key=abs)
---
SortKey
a = [3, 1]
a.sort(key=lambda x: -x)
---
KeyInput
a = [3, 1]
b = min(a, key=lambda x, y: x)
---
Absent
f = lambda x: x + 1
---
KeyRow
m = [[1, 2], [3, 4]]
r = min(m, key=lambda r: r[1])
---
OneName
d = {1: 2}
k, v = min(d.items(), key=lambda p: p[1])
---
NoneValue
x = None + 1
---
NoneValue
robot.wait(None)
---
NoneValue
x = None < 3
---
Slice
s = "abc"
robot.write(s[::-1])
---
TextMethod
s = "abc"
robot.write(s.upper())
---
TextPart
s = "abc"
robot.write("a" in s)
---
ListUse
s = "abc"
s[0] = "x"
---
Inputs
import random
robot.write(random.gauss())
---
Inputs
robot.write(pow(2, 3, 5, 7))
---
Whole
x = 1.5 & 2
---
Unknown
g = {"a": [1]}
g.setdefault("b", []).append(2)
---
DictValue
g = {"a": [1]}
g["a"] = 5
---
Inputs
s = "a b"
x = s.split(sep)
---
Inputs
s = "a b"
a = s.split(",", 1)
---
Unknown
x = 3
x.append(4)
---
DecimalComma
assert (1, "text")
---
ListUse
d = {}
x = d["k"]["j"]
---
LoopResize
s = {1, 2}
for x in s:
    s.add(x + 1)
---
SetItem
s = {1, [2]}
---
ListUse
import random
s = {1, 2}
x = random.choice(s)
"""

# Lessons that stop, with the name of the fault. Python stops there, too.
FAULTS = {
    "x = None\ny = x + 1": "MATH",
    "v = None\nif v < 3:\n    robot.write(1, 1)": "MATH",
    "a = [1, None]\nrobot.write(sum(a), 1)": "MATH",
    "a = [2, None]\na.sort()": "MATH",
    "v = None\nrobot.wait(v)": "MATH",
    "x = 3\nassert x > 4, 'too small'": "ASSERTION",
    "x = 3\nassert x < 4, 'too large'": "DONE",
    "d = {'a': [1]}\nrobot.write(d['b'][0], 1)": "ITEM",
    "d = {'a': [1]}\nrobot.write(d['a'][1], 1)": "ITEM",
    "d = {'a': [1], 'b': [2]}\nd['a'][1] = 3": "ITEM",
    "d = {'a': [1]}\nd['a'].remove(4)": "ITEM",
    "d = {}\nd['a'] = [1]\nd['b'].append(4)": "ITEM",
    "x = pow(2, -1, 4)": "MATH",
    "x = pow(2, 1, 0)": "VALUE",
    "s = {1}\ns.remove(3)": "ITEM",
    "s = {1}\ns.discard(3)": "DONE",
    "s = set()\ns.pop()": "ITEM",
    "w = 'abc'\nrobot.write(w[3], 1)": "ITEM",
    "i = 4\nw = 'abc'\nrobot.write(w[-i], 1)": "ITEM",
    "a = []\nrobot.write(min(a, key=abs), 1)": "ITEM",
}

START = """import math
def odd(q):
    return {v for v in q if v % 2}
def first(q, m):
    for v in q:
        if v > m:
            return v
a = [1, 2, 3]
s = {1, 2, 5}
t = {2, 3}
g = {1: [2, 3], 2: [3], 3: []}
q = {1: 5, 2: None}
w = 'hello'
u = 'a bc'
words = ['x', 'yz']
letters = list('abcdefgh lo')
z = None
i = 1
x = 2
"""
END = """robot.write(a, 9)
robot.write(sorted(s), 9)
robot.write(sorted(t), 9)
robot.write(g, 9)
robot.write(x, 9)
robot.write(w, 9)
robot.write(u, 9)
robot.write(words, 9)
robot.write(z, 9)
"""
# <set>, <list> and so on stand for one of the lines here. The first ones need nothing else.
PARTS = {
    "n": ("1", "2", "3", "0", "-1", "i", "x", "i + 1", "len(a)", "x % 3", "5"),
    "key": ("1", "2", "3", "i", "x % 4"),
    "at": ("0", "-1", "i", "1"),
    "set": ("s", "t", "{<n>, <n>}", "{<n>}", "(<set> & <set>)", "(<set> | <set>)", "(<set> - <set>)", "(<set> ^ <set>)",
            "{v % 3 for v in <set>}", "{v + x for v in <list> if v in s}", "{v for v in <set> if v > 1}", "set(<list>)",
            "s.union(<set>)", "t.intersection(<set>)", "s.difference(<set>)", "t.symmetric_difference(<set>)",
            "s.copy()", "odd(a)", "set()"),
    "list": ("a", "g[1]", "[<n>, <n>]", "g[<key>]", "g.get(<key>, [])", "sorted(<set>)", "sorted(<list>)",
             "[v + <n> for v in <list>]", "[v * <n> for v in <list>]", "list(g)", "list(g[<key>])", "<list> + <list>"),
    "text": ("w", "u", "'hello'", "'a b  c'", "''", "w[<at>]", "u[<at>]", "w[1:]", "u[:2]", "w[-2:]", "u[i:]", "w[:-1]",
             "<text> + <text>", "words[<at>]"),
    "test": ("x > 1", "<n> in <set>", "<n> in <list>", "<n> not in <set>", "<set> <= <set>", "<set> < <set>",
             "<set> >= <set>", "<set> == <set>", "<set> != <set>", "any(v > 1 for v in <list>)", "s",
             "all(v % 2 for v in <set>)", "any(v in t for v in <list> if v != x)", "<value> < <value>", "z is None",
             "first(a, x) is not None", "q.get(i) == None", "not t", "not g[2]", "g", "s.issubset(<set>)",
             "t.isdisjoint(<set>)", "<test> and <test>", "<test> or <test>", "a and a[0] < 2", "<text> == <text>",
             "<key> in g and g[<key>] and len(g[1]) > 1"),
    "value": ("x", "<n>", "len(<set>)", "len(<list>)", "len(<text>)", "len(g[<key>])", "sum(<set>)", "sum(<list>)",
              "math.gcd(<value>, <value>)", "pow(<value>, x % 5, 7)", "pow(<value>, 2, i + 3)", "(<value> & <value>)",
              "(<value> | <value>)", "(<value> ^ <value>)", "(<n> << 2)", "(<n> >> i)", "a[<at>]", "g[<key>][<at>]",
              "min(<list>, key=lambda v: abs(v - x))", "max(<list>, key=lambda v: v % 3)", "letters.index(w[0])",
              "(1 if <test> else 0)", "max(<list>)", "~<n>", "sum(v * v for v in <list> if v < 9)"),
    "line": ("x = <value>", "s = <set>", "t = <set>", "s |= <set>", "t &= <set>", "s -= <set>", "t ^= <set>",
             "s.add(<value>)", "t.discard(<value>)", "s.update(<list>)", "t.update(<set>)", "g[<key>] = <list>",
             "g[<key>].append(<value>)", "g[<key>].extend(<list>)", "g[<key>] += <list>", "g[<key>][<at>] = <value>",
             "g[1][<at>] += <value>", "g[2][0] *= 2", "if 2 in g and len(g) > 2:\n    del g[2]", "g[<key>].sort()",
             "g[<key>].reverse()", "g[<key>].pop(0)", "g[<key>].insert(0, x)", "g[<key>].remove(i)", "g[<key>].clear()",
             "a = <list>", "z = None", "z = first(a, x)", "z = q.get(i)", "z = <value>", "x = g[<key>].pop() + <value>",
             "while s:\n    x += s.pop()", "for k, r in g.items():\n    x = (x + k * sum(r)) % 50", "w = <text>",
             "u = <text>", "words = (<text>).split()", "words = (<text>).split('l')", "words = (<text>).split(' ')",
             "assert <test> or True", "robot.write(<value>, 1)"),
    "block": ("<line>", "if <test>:\n    <line>\nelse:\n    <line>", "for v in sorted(<set>):\n    x = v + x % 7\n    <line>",
              "for k in list(g):\n    x += k * len(g[k]) % 5\n    <line>", "for c in <text>:\n    robot.write(c, 1)\n    <line>",
              "n = 0\nwhile n < 4 and (<test>):\n    n += 1\n    <line>"),
}


def grown(chance, name, deep=2):
    """One of the parts above, with other parts in its gaps."""
    found = chance.choice(PARTS[name][:None if deep else 2])
    while "<" in found and (gap := next((x for x in PARTS if f"<{x}>" in found), None)):
        part = grown(chance, gap, deep if name in ("block", "line") else deep - 1 if deep else 0)
        if gap == "line":
            part = part.replace("\n", "\n    ")
        found = found.replace(f"<{gap}>", part, 1)
    return found


def program(chance):
    return START + "\n".join(grown(chance, "block") for _ in range(chance.randint(3, 8))) + "\n" + END


def plain(line):
    """The same text on the screen and in Python: the EV3 has about seven digits and short lines."""
    return "." not in line and len(line) < 200 and not re.search(r"\d{7}", line)


class Sets(TestCase):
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
        for source, name in FAULTS.items():
            with self.subTest(source=source):
                self.assertEqual(compiled(source)[1].name, name)
                if name == "DONE":
                    shown(source)
                else:
                    self.assertRaises((ValueError, ArithmeticError), shown, source)

    def test_random(self):
        chance, kept = random.Random(3), 0
        for _ in range(1500 // PART):
            source = program(chance)
            try:
                expected = python(source)
            except (ValueError, KeyError, IndexError, TypeError, ZeroDivisionError):
                continue
            if not all(map(plain, expected)):
                continue
            with self.subTest(source=source):
                try:
                    found = shown(source)
                except Refusal as error:
                    self.assertIn(error.code, ("RowCopy", "ArrayCopy", "ListCopy", "StoreFirst", "ListUse", "NameList"))
                    continue
                self.assertEqual(found, expected)
                kept += 1
                if kept % 4 == 0:       # a line on the EV3 has 23 characters or more
                    lines, result = compiled(source)
                    self.assertEqual(([x[:23] for x in lines], result), ([x[:23] for x in expected], Result.DONE))
        self.assertGreater(kept, 500 // PART)


if __name__ == "__main__":
    main()
