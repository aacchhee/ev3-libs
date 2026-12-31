"""Write some Python in a simpler way with the same meaning, before reader.Reader looks at it.

    deque([1, 2])               [1, 2]
    q.popleft()                 q.pop(0)
    any(numbers)                any(x for x in numbers)
    min(names, key=len)         min(len(x) for x in names), marked as keyed
"""

import ast

from .steps import refuse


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
            elif f.id in ("min", "max") and [k.arg for k in n.keywords] == ["key"] and n.args:
                return self.keyed(n, n.keywords[0].value)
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

    def keyed(self, n, key):
        """min(names, key=…) gives the first item with the smallest key."""
        if isinstance(key, ast.Constant) and key.value is None:
            n.keywords = []
            return n
        source = n.args[0] if len(n.args) == 1 else self.at(n, ast.List(n.args, ast.Load()))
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
        n.args, n.keywords, n.keyed = [self.each(n, name, value, source)], [], True
        return n
