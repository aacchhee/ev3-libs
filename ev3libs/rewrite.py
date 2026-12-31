"""Write some Python in a simpler way with the same meaning, before reader.Reader looks at it.

    deque([1, 2])               [1, 2]
    q.popleft()                 q.pop(0)
    any(numbers)                any(x for x in numbers)
    min(names, key=len)         min(len(x) for x in names), marked as keyed
    names.sort(key=len)         names.sort(len(x) for x in names), marked as keyed
    tuple(row)                  list(row)
"""

import ast
from copy import deepcopy

from .steps import attribute, refuse


def simpler(tree, fresh):
    own = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    Simpler(fresh, own, *queues(tree)).visit(tree)


def queues(tree):
    """The names of deque itself and of the module it comes from."""
    names, modules = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module == "collections":
            names |= {a.asname or a.name for a in n.names if a.name == "deque"} or {"deque"} & {
                "deque" for a in n.names if a.name == "*"}
        elif isinstance(n, ast.Import):
            modules |= {a.asname or a.name for a in n.names if a.name == "collections"}
    return names, modules


class Simpler(ast.NodeTransformer):
    def __init__(self, fresh, own, names, modules):
        self.fresh, self.own, self.names, self.modules = fresh, own, names, modules

    def is_deque(self, f):
        return isinstance(f, ast.Name) and f.id in self.names or isinstance(f, ast.Attribute) and isinstance(
            f.value, ast.Name) and f.value.id in self.modules and f.attr == "deque"

    def visit_Call(self, n):
        self.generic_visit(n)
        f = n.func
        if self.is_deque(f):
            return self.queue(n)
        if isinstance(f, ast.Attribute) and (self.names or self.modules):
            if f.attr == "popleft" and not n.args and not n.keywords:
                f.attr, n.args = "pop", [self.at(n, ast.Constant(0))]
            elif f.attr == "appendleft" and len(n.args) == 1 and not n.keywords:
                f.attr, n.args = "insert", [self.at(n, ast.Constant(0)), *n.args]
        if isinstance(f, ast.Name) and f.id not in self.own:
            if f.id in ("any", "all") and len(n.args) == 1 and not n.keywords:
                if not isinstance(n.args[0], ast.GeneratorExp):
                    name = self.fresh("item")
                    n.args = [self.each(n, name, ast.Name(name, ast.Load()), n.args[0])]
            elif f.id == "tuple" and len(n.args) == 1 and not n.keywords:
                return self.at(n, ast.Call(ast.Name("list", ast.Load()), n.args, []))
            elif f.id in ("min", "max", "sorted") and n.args:
                return self.ruled(n, f.id)
        if isinstance(f, ast.Attribute) and f.attr == "sort" and not n.args:
            return self.ruled(n, "sort")
        return n

    def visit_Subscript(self, n):
        """max(d.items(), key=…)[0] is a key."""
        self.generic_visit(n)
        call, owner = getattr(n.value, "entries", (None, None))
        if call and call.func.id != "sorted" and isinstance(n.slice, ast.Constant) and n.slice.value in (0, 1) and isinstance(
                n.ctx, ast.Load):
            return call if n.slice.value == 0 else self.at(n, ast.Subscript(deepcopy(owner), call, ast.Load()))
        return n

    def visit_Assign(self, n):
        """name, score = max(d.items(), key=…)"""
        self.generic_visit(n)
        call, owner = getattr(n.value, "entries", (None, None))
        t = n.targets[0]
        if call and call.func.id != "sorted" and len(n.targets) == 1 and isinstance(t, (ast.Tuple, ast.List)) and len(
                t.elts) == 2 and all(isinstance(x, ast.Name) for x in t.elts):
            key = ast.Name(t.elts[0].id, ast.Load())
            if not {x.id for x in t.elts} & {x.id for x in ast.walk(owner) if isinstance(x, ast.Name)}:
                return [self.at(n, ast.Assign([t.elts[0]], call)), self.at(n, ast.Assign(
                    [t.elts[1]], ast.Subscript(deepcopy(owner), key, ast.Load())))]
        return n

    @staticmethod
    def at(n, new):
        """A new part of the lesson that stands where n does."""
        for x in ast.walk(new):
            if not hasattr(x, "lineno"):
                ast.copy_location(x, n)
        return new

    def queue(self, n):
        """A list can do what a deque does here."""
        if n.keywords or len(n.args) > 1:
            refuse(n, "Check the inputs for deque", "Inputs", name="deque")
        if not n.args:
            return self.at(n, ast.List([], ast.Load()))
        first = n.args[0]
        if isinstance(first, (ast.List, ast.Tuple)):
            return self.at(n, ast.List(first.elts, ast.Load()))
        if isinstance(first, (ast.ListComp, ast.GeneratorExp)):
            return self.at(n, ast.ListComp(first.elt, first.generators))
        return self.at(n, ast.Call(ast.Name("list", ast.Load()), [first], []))

    def each(self, n, name, value, source):
        return self.at(n, ast.GeneratorExp(value, [ast.comprehension(ast.Name(name, ast.Store()), source, [], 0)]))

    def ruled(self, n, name):
        """min(), max(), sorted() and sort() with a key, or with the entries of a dictionary."""
        keys = [k.value for k in n.keywords if k.arg == "key" and not (
            isinstance(k.value, ast.Constant) and k.value.value is None)]
        n.keywords = [k for k in n.keywords if k.arg != "key"]
        source = n.func.value if name == "sort" else n.args[0]
        if len(n.args) == 1 and attribute(source, "items") and not source.args and isinstance(source.func.value, ast.Name):
            return self.entries(n, source.func.value, keys[0] if keys else None)
        if keys and (len(n.args) < 2 or name in ("min", "max")):
            return self.keyed(n, keys[0], deepcopy(source) if name == "sort" else source)
        return n

    def entries(self, n, owner, key):
        """sorted(d.items(), key=lambda e: e[1]) goes through the keys: [[k, d[k]] for k in sorted(d, key=…)]"""
        name = self.fresh("key")
        if key is None:
            key = ast.parse("lambda entry: entry[0]", mode="eval").body
        if not isinstance(key, ast.Lambda) or len(key.args.args) != 1:
            refuse(n, "Use a function with one input", "KeyInput")
        old, item = key.args.args[0].arg, lambda: ast.Name(name, ast.Load())
        lookup = lambda: ast.Subscript(deepcopy(owner), item(), ast.Load())     # noqa: E731

        class Entry(ast.NodeTransformer):
            def visit_Subscript(self, x):
                if isinstance(x.value, ast.Name) and x.value.id == old and isinstance(
                        x.slice, ast.Constant) and x.slice.value in (0, 1):
                    return lookup() if x.slice.value else item()
                return self.generic_visit(x)

            def visit_Name(self, x):
                if x.id == old:
                    refuse(n, "Use the key or the value", "KeyInput")
                return x

        value = Entry().visit(key.body)
        source = ast.Call(ast.Attribute(deepcopy(owner), "keys", ast.Load()), [], [])
        n.args, n.keyed = [self.each(n, name, value, source)], True
        again = self.fresh("key")
        out = ast.ListComp(ast.List([ast.Name(again, ast.Load()), ast.Subscript(deepcopy(owner), ast.Name(
            again, ast.Load()), ast.Load())], ast.Load()), [ast.comprehension(ast.Name(again, ast.Store()), n if (
                n.func.id == "sorted") else ast.List([n], ast.Load()), [], 0)])
        if n.func.id != "sorted":
            out = ast.Subscript(out, ast.Constant(0), ast.Load())
        out.entries = n, owner
        return self.at(n, out)

    def keyed(self, n, key, source):
        """min(names, key=…) gives the first item with the smallest key."""
        source = source if len(n.args) < 2 else self.at(n, ast.List(n.args, ast.Load()))
        if isinstance(key, ast.Lambda):
            a = key.args
            if len(a.args) != 1 or a.vararg or a.kwarg or a.kwonlyargs or a.posonlyargs or a.defaults:
                refuse(n, "Use a function with one input", "KeyInput")
            name, value = a.args[0].arg, key.body
        else:
            name = self.fresh("item")
            item = ast.Name(name, ast.Load())
            if isinstance(key, ast.Attribute) and key.attr == "get":        # key=distance.get
                value = ast.Subscript(key.value, item, ast.Load())
            elif isinstance(key, (ast.Name, ast.Attribute)):
                value = ast.Call(key, [item], [])
            else:
                refuse(n, "Use a function with one input", "KeyInput")
        n.args, n.keyed = [self.each(n, name, value, source)], True
        return n
