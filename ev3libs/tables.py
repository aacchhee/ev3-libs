"""Read tables, dictionaries and a small part of numpy, for reader.Reader.

Python finds out while running what a name holds. The EV3 has to know it beforehand, so
each name keeps one shape in the whole lesson:

    list      [1, 2]              a list on the EV3
    table     [[1, 2], [3, 4]]    rows of one length
    dict      {"a": 1}            two lists: the keys and the values
    set       {1, 2}              see sets.py, and pairs.py for {(1, 2)}
    groups    {"a": [1, 2]}       a dictionary of lists, see sets.py
    vector    np.array([1, 2])    a list that calculates
    matrix    np.eye(2)           a table that calculates

A row that is taken out of a table is a copy on the EV3. In Python it is the row itself.
Where that could make a difference, the reader refuses the line and asks for list(...).
"""

import ast

from .pairs import KEYED, Pairs, looked_at
from .sets import JOINING, SET_OPERATORS, Sets
from .steps import attribute, node, refuse, returns

LISTS, TABLES, ARRAYS = ("list", "vector"), ("table", "matrix"), ("vector", "matrix")
ROWS = {"table": "list", "matrix": "vector", "groups": "list"}      # what m[i] and g[key] are
ELEMENTWISE = {ast.Add: "plus", ast.Sub: "minus", ast.Mult: "multiply", ast.Div: "divide", ast.Pow: "power"}
# Python's math has these under another name, or the same. They work on one number.
SCALAR = {**{name: name for name in ("ceil", "cos", "degrees", "exp", "fabs", "floor", "hypot", "log", "log10",
                                     "log2", "radians", "sin", "sqrt", "tan", "trunc")},
          "abs": "fabs", "absolute": "fabs", "arccos": "acos", "arcsin": "asin", "arctan": "atan", "arctan2": "atan2",
          "deg2rad": "radians", "rad2deg": "degrees", "power": "pow"}
FOLDS = {"sum": "total", "min": "lowest", "max": "highest", "amin": "lowest", "amax": "highest", "mean": "total"}
MAKES = ("array", "asarray", "zeros", "ones", "full", "eye", "identity", "transpose", "dot", "matmul", "linalg.inv",
         "linalg.solve")
NUMPY = (*MAKES, *SCALAR, *FOLDS, "linalg.norm", "pi", "e", "inf")
CHANGING = ("append", "clear", "extend", "insert", "pop", "remove", "reverse", "sort", "update", "setdefault",
            "add", "discard")


def rowwise(n):
    """m[i], not m[1:3] or m[i, j]"""
    return isinstance(n, ast.Subscript) and not isinstance(n.slice, (ast.Slice, ast.Tuple))


def copied(x):
    """m[i].copy(), marked as a row"""
    new = ast.copy_location(ast.Call(ast.copy_location(ast.Attribute(x, "copy", ast.Load()), x), [], []), x)
    new.row = True
    return new


class Tables(Pairs, Sets):
    """What each name holds, and the steps for tables, dictionaries and arrays."""

    # Shapes

    def find_numpy(self, tree):
        """The names under which the lesson knows numpy."""
        self.numpy_modules, self.numpy_names = {}, {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    if a.name in ("numpy", "numpy.linalg"):
                        self.numpy_modules[a.asname or "numpy"] = "linalg." if a.asname and "." in a.name else ""
            elif isinstance(n, ast.ImportFrom) and n.module in ("numpy", "numpy.linalg"):
                prefix = "linalg." if n.module != "numpy" else ""
                for a in n.names:
                    if a.name == "*":
                        self.numpy_names.update({x[len(prefix):]: x for x in NUMPY if x.startswith(prefix)
                                                 and "." not in x[len(prefix):]})
                    elif prefix + a.name == "linalg":
                        self.numpy_modules[a.asname or a.name] = "linalg."
                    else:
                        self.numpy_names[a.asname or a.name] = prefix + a.name

    def numpy(self, f):
        """The name of a numpy function, such as "linalg.inv", or None."""
        if isinstance(f, ast.Name):
            return self.numpy_names.get(f.id)
        if isinstance(f, ast.Attribute):
            if isinstance(f.value, ast.Name) and f.value.id in self.numpy_modules:
                return self.numpy_modules[f.value.id] + f.attr
            inner = self.numpy(f.value) if isinstance(f.value, ast.Attribute) else None
            return f"{inner}.{f.attr}" if inner else None
        return None

    def find_shapes(self, tree):
        """What each name of the lesson holds. Go on until nothing new turns up."""
        self.shapes, self.given = {}, {}
        self.paired_names, self.pairing = set(), set()      # names and functions with pairs in their sets or keys
        nodes = list(ast.walk(tree))
        while True:
            before = dict(self.shapes), dict(self.given), len(self.paired_names), len(self.pairing)
            for n in nodes:
                self.note_pairs(n)
                if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
                    for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                        self.bind(t, n.value)
                        if self.by_key(t) and self.shape(n.value) == "list" and self.shape(t.value) == "dict":
                            self.hold_lists(t.value)
                elif isinstance(n, (ast.For, ast.comprehension)):
                    self.bind_items(n.target, n.iter)
                elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name):
                    if self.shape(n.target) == "list" and self.shape(n.value) == "table":
                        self.hold(n.target, "table")
                elif attribute(n, "append") and len(n.args) == 1 and isinstance(n.func.value, ast.Name):
                    if self.shape(n.args[0]) in LISTS:
                        self.hold(n.func.value, "table")
                elif attribute(n, "append", "extend") and self.by_key(n.func.value) and self.shape(
                        n.func.value.value) == "dict":
                    self.hold_lists(n.func.value.value)
                elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in self.functions:
                    fn = self.functions[n.func.id]
                    every = [a.arg for a in fn.args.args]
                    for name, v in [*zip(every, n.args), *((k.arg, k.value) for k in n.keywords)]:
                        self.merge_shape((fn.name, name), self.shape(v))
                        if self.shape(v) == "dict" and self.shapes.get((fn.name, name)) == "groups":
                            self.hold_lists(v)      # add(g, a, b) puts the first list in g
            for fn in self.functions.values():
                self.given[fn.name] = self.returned(fn)
                if self.given[fn.name] in ("set", *KEYED) and any(self.holds_pairs(r.value) for r in returns(fn)):
                    self.pairing.add(fn.name)
            if before == (self.shapes, self.given, len(self.paired_names), len(self.pairing)):
                break

    def hold(self, name, shape):
        self.merge_shape(self.key(name), shape)

    def hold_lists(self, n):
        if isinstance(n, ast.Name):
            self.hold(n, "groups")

    def merge_shape(self, key, shape):
        old = self.shapes.get(key)
        if shape is None or old == shape or old == "mixed":
            return
        # xs = [] can become a table when it gets its first row.
        self.shapes[key] = shape if old is None else {frozenset(("list", "table")): "table", frozenset(
            ("dict", "groups")): "groups"}.get(frozenset((old, shape)), "mixed")

    def bind(self, target, value):
        if isinstance(target, ast.Name):
            self.hold(target, self.shape(value))
        elif isinstance(target, (ast.Tuple, ast.List)):
            parts = value.elts if isinstance(value, (ast.Tuple, ast.List)) else None
            shapes = list(map(self.shape, parts)) if parts else self.given_shapes(value)
            for t, shape in zip(target.elts, shapes or ()):
                if isinstance(t, ast.Name):
                    self.hold(t, shape)

    def bind_items(self, target, source):
        """The shape of the items that a loop goes through."""
        entries = source.func.value if attribute(source, "items") else getattr(source, "entries", (None, None))[1]
        if entries and (attribute(source, "items") or isinstance(target, ast.Tuple)):
            if isinstance(target, ast.Tuple) and len(target.elts) == 2:
                for t, sure in zip(target.elts, (self.holds_pairs(entries), self.shape(entries) == "groups")):
                    if sure and isinstance(t, ast.Name):
                        self.hold(t, "list")
            return
        if attribute(source, "values") and self.shape(source.func.value) == "groups" and isinstance(target, ast.Name):
            return self.hold(target, "list")
        call = source.func.id if isinstance(source, ast.Call) and isinstance(source.func, ast.Name) else None
        if call == "enumerate" and source.args and isinstance(target, ast.Tuple) and len(target.elts) == 2:
            self.bind_items(target.elts[1], source.args[0])
        elif call == "zip" and isinstance(target, ast.Tuple):
            for t, v in zip(target.elts, source.args):
                self.bind_items(t, v)
        elif call == "reversed" and source.args:
            self.bind_items(target, source.args[0])
        elif isinstance(target, ast.Name):
            self.hold(target, ROWS.get(self.shape(source)) if self.shape(source) in TABLES else "list" if self.gives_pairs(
                source) else None)

    def returned(self, fn):
        """The shape that a function gives back, or a list of shapes for several values."""
        found = []
        for value in (n.value for n in returns(fn) if n.value is not None):
            shape = list(map(self.shape, value.elts)) if isinstance(value, ast.Tuple) else self.shape(value)
            if shape not in found:
                found.append(shape)
        return found[0] if len(found) == 1 else None

    def given_shapes(self, n):
        """The shapes of several values that a function gives back."""
        given = self.given.get(n.func.id) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) else None
        return given if isinstance(given, list) else None

    def shape(self, n):
        """What an expression gives: one of the shapes above, or None for a number or a text."""
        if isinstance(n, ast.Name):
            return self.shapes.get(self.key(n))
        if isinstance(n, (ast.List, ast.Tuple)):
            return "table" if any(self.shape(x) in LISTS for x in n.elts) else "list"
        if isinstance(n, (ast.ListComp, ast.GeneratorExp)):
            return "table" if self.shape(n.elt) in LISTS else "list"
        if isinstance(n, (ast.Dict, ast.DictComp)):
            values = n.values if isinstance(n, ast.Dict) else [n.value]
            return "groups" if any(self.shape(x) == "list" for x in values) else "dict"
        if isinstance(n, (ast.Set, ast.SetComp)):
            return "set"
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return self.array_shape(n.operand)
        if isinstance(n, ast.BinOp):
            a, b = self.shape(n.left), self.shape(n.right)
            if isinstance(n.op, ast.MatMult):
                return self.product_shape(a, b)
            if type(n.op) in SET_OPERATORS and "set" in (a, b):
                return "set"
            if a in ARRAYS or b in ARRAYS:
                return "matrix" if {a, b} & set(TABLES) else "vector"
            if isinstance(n.op, ast.Add):
                return "table" if "table" in (a, b) else "list" if "list" in (a, b) else None
            return a or b if isinstance(n.op, ast.Mult) else None
        if isinstance(n, ast.Subscript):
            inside = self.shape(n.value)
            if isinstance(n.slice, ast.Slice):
                return inside
            return ROWS.get(inside) if rowwise(n) or inside == "groups" else None
        if isinstance(n, ast.Attribute):
            return self.array_shape(n.value) if n.attr == "T" else None
        return self.call_shape(n) if isinstance(n, ast.Call) else None

    def array_shape(self, n):
        shape = self.shape(n)
        return shape if shape in ARRAYS else None

    @staticmethod
    def product_shape(a, b):
        if a is None or b is None:
            return None
        upright, across = b in LISTS, a in LISTS
        return None if upright and across else "vector" if upright or across else "matrix"

    def call_shape(self, n):
        f, args = n.func, n.args
        name = self.numpy(f)
        if name:
            first = self.shape(args[0]) if args else None
            if name in ("array", "asarray"):
                return {"list": "vector", "table": "matrix"}.get(first, first)
            if name in ("zeros", "ones", "full"):
                size = args[0] if args else None
                return "matrix" if isinstance(size, (ast.Tuple, ast.List)) and len(size.elts) == 2 or isinstance(
                    size, ast.Attribute) and self.shape(size.value) in TABLES else "vector"
            if name in ("eye", "identity", "linalg.inv"):
                return "matrix"
            if name == "transpose":
                return {"list": "vector", "table": "matrix"}.get(first, first)
            if name in ("dot", "matmul") and len(args) == 2:
                return self.product_shape(first, self.shape(args[1]))
            if name == "linalg.solve" and len(args) == 2:
                return "matrix" if self.shape(args[1]) in TABLES else "vector"
            return None
        if isinstance(f, ast.Attribute):
            inside = self.shape(f.value)
            if f.attr == "copy" or f.attr == "transpose" and inside in ARRAYS:
                return inside
            if f.attr == "dot" and inside in ARRAYS and len(args) == 1:
                return self.product_shape(inside, self.shape(args[0]))
            if f.attr in ("keys", "values") and inside == "dict" or f.attr == "keys" and inside == "groups":
                return "table" if f.attr == "keys" and self.holds_pairs(f.value) else "list"
            if f.attr == "pop" and inside == "set" and self.holds_pairs(f.value):
                return "list"
            if f.attr in JOINING and inside == "set":
                return "set"
            if f.attr == "split" and inside is None:
                return "list"
            if f.attr == "get" and inside == "groups":
                return "list"
            return {"table": "list"}.get(inside) if f.attr == "pop" else None
        if isinstance(f, ast.Name):
            if f.id in self.functions:
                given = self.given.get(f.id)
                return None if isinstance(given, list) else given
            if f.id == "dict":
                return "groups" if args and self.shape(args[0]) == "groups" else "dict"
            if f.id == "set":
                return "set"
            if f.id in ("list", "sorted"):
                first = looked_at(n) if getattr(n, "keyed", False) else args[0] if args else None
                return "table" if first is not None and self.gives_pairs(first) else "list"
            if getattr(n, "keyed", False):
                return "list" if self.gives_pairs(looked_at(n)) else None
        return None

    def separate_inputs(self):
        """def f(x): x = x + 1 leaves the list of the caller alone. Give the new one a name of its own."""
        found = False
        loops = [x for b in self.body for x in ast.walk(b) if isinstance(x, (ast.ListComp, ast.GeneratorExp,
                                                                                 ast.DictComp, ast.SetComp))]
        for n in loops:
            for x in [x for g in n.generators for x in ast.walk(g.target) if isinstance(x, ast.Name)]:
                # [x for x in s] leaves another x alone.
                key = self.key(x)
                if self.shapes.get(key) and any(other not in n.generators for other in self.assigned[key]):
                    outside, name, new = {id(y) for y in ast.walk(n.generators[0].iter)}, x.id, self.fresh(x.id)
                    self.made.discard(new)
                    found = True
                    for y in ast.walk(n):
                        if isinstance(y, ast.Name) and y.id == name and id(y) not in outside:
                            y.id = new
        for fn in self.functions.values():
            for name in [a.arg for a in fn.args.args]:
                key = fn.name, name

                def binds(n):
                    targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(
                        n, (ast.For, ast.AnnAssign)) else ()
                    return [x for t in targets for x in (t.elts if isinstance(t, (ast.Tuple, ast.List)) else [t])
                            if isinstance(x, ast.Name) and x.id == name]

                if self.shapes.get(key) is None or not any(map(binds, ast.walk(fn))):
                    continue
                at = next(i for i, n in enumerate(fn.body) if any(map(binds, ast.walk(n))))
                first, later, new = fn.body[at], fn.body[at + 1:], self.fresh(name)
                self.made.discard(new)
                found, after = True, binds(first)
                if after:
                    later += [*first.body, *first.orelse] if isinstance(first, ast.For) else []
                else:           # only some of the time, so begin with a copy
                    if self.touches(fn, key):
                        refuse(first, "Give the new list another name", "ListName", name=name)
                    copy = ast.Assign([ast.Name(new, ast.Store())], ast.Call(ast.Attribute(
                        ast.Name(name, ast.Load()), "copy", ast.Load()), [], []))
                    for x in ast.walk(copy):
                        ast.copy_location(x, first)
                    copy.value.whole = True
                    fn.body.insert(at, copy)
                    later = [first, *later]
                for x in [*after, *(x for n in later for x in ast.walk(n))]:
                    if isinstance(x, ast.Name) and x.id == name:
                        x.id = new
        return found

    def rows_apart(self, tree):
        """Write m[i] as m[i].copy() where the whole row is used, and a dictionary as its keys."""
        def keys(x):
            return ast.copy_location(ast.Call(ast.copy_location(ast.Attribute(x, "keys", ast.Load()), x), [], []), x)

        def change(x, parent, field):
            if rowwise(x) and isinstance(x.ctx, ast.Load) and self.shape(x.value) in TABLES and not (
                    field == "value" and rowwise(parent)):
                return copied(x)
            if self.by_key(x) and isinstance(x.ctx, ast.Load) and self.shape(x.value) == "groups" and not (
                    field == "value" and (rowwise(parent) and not isinstance(parent.ctx, ast.Load)
                                          or isinstance(parent, ast.Attribute) and parent.attr in CHANGING)):
                return copied(x)
            if attribute(x, "pop") and self.shape(x.func.value) == "table" and not isinstance(parent, ast.Expr):
                return copied(x)
            if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and self.shape(x) in ("dict", "groups") and (
                    field in ("iter", "comparators") or isinstance(parent, ast.Call) and isinstance(
                        parent.func, ast.Name) and field == "args" and parent.func.id not in self.functions
                    and parent.func.id in ("sorted", "list", "sum", "min", "max", "enumerate", "zip", "len", "tuple",
                                                              "set")):
                return keys(x)
            return x

        self.home = {}      # a statement -> the statement around it, and the statements beside it
        for parent in list(ast.walk(tree)):
            for field, value in list(ast.iter_fields(parent)):
                if isinstance(value, list):
                    value[:] = [change(x, parent, field) if isinstance(x, ast.expr) else x for x in value]
                    self.home.update((id(x), (parent, value)) for x in value if isinstance(x, ast.stmt))
                elif isinstance(value, ast.expr):
                    setattr(parent, field, change(value, parent, field))

    def sort_out(self):
        """Note which names are lists, tables and dictionaries."""
        self.tables, self.dicts, self.groups = set(), {}, {}
        self.pair_lists = set()         # lists on the EV3 in which every item stands for a pair
        for key, shape in self.shapes.items():
            if isinstance(key, tuple) and key[1] in [a.arg for a in self.functions[key[0]].args.args]:
                continue        # an input stands for the list that the function is called with
            self.register(key, shape, key in self.paired_names)

    def register(self, name, shape, pairs=False):
        """Get a name ready to hold this shape. With pairs, its items or its keys are pairs."""
        if shape in LISTS or shape == "set":
            self.lists.add(name)
        elif shape is not None:
            self.lists.discard(name)
        if shape in TABLES:
            self.tables.add(name)
        elif shape == "dict" and name not in self.dicts:
            word = name if isinstance(name, str) else name[1]
            self.dicts[name] = self.fresh(f"{word[:20]}_keys"), self.fresh(f"{word[:20]}_values")
            self.lists.update(self.dicts[name])
        elif shape == "groups" and name not in self.groups:
            word = name if isinstance(name, str) else name[1]
            self.groups[name] = tuple(self.fresh(f"{word[:20]}_{part}") for part in ("keys", "starts", "items"))
            self.lists.update(self.groups[name])
        if pairs:
            self.pair_lists.add(self.keys_of(name))
        return name

    def receiver(self):
        """The name and the shape of what the current statement gives new content."""
        n = self.now
        target = (n.targets[0] if isinstance(n, ast.Assign) else n.target if isinstance(n, (
            ast.AnnAssign, ast.AugAssign)) else n.value.func.value if attribute(
                getattr(n, "value", None), "append", "extend") else None)
        while isinstance(target, ast.Subscript):        # m[i] = row
            target = target.value
        return (self.key(target), self.shape(target)) if isinstance(target, ast.Name) else (None, None)

    # Names

    def known_as(self, n, place, names):
        """The name on the EV3, if this Python name is one of these."""
        if not isinstance(n, ast.Name):
            return None
        if n.id in place.lists:
            name = place.lists[n.id]
            return name if name in names else None
        name = place.renamed.get(n.id, n.id)
        if self.key(n) in names or name != n.id and name in names:
            if name not in names:       # a name of one function
                self.register(name, self.shapes[self.key(n)], self.key(n) in self.paired_names)
            return name
        return None

    def table_name(self, n, place):
        return self.known_as(n, place, self.tables)

    def dict_name(self, n, place):
        return self.known_as(n, place, self.dicts)

    def any_name(self, n, place):
        return (self.list_name(n, place) or self.table_name(n, place) or self.dict_name(n, place)
                or self.group_name(n, place))

    def really(self, names):
        """A dictionary stands for its two lists when we look at what a line reads and changes."""
        out = set(names)
        for name in names:
            sign, word = "=" * name.startswith("="), name.lstrip("=")
            out |= {sign + x for x in (*self.dicts.get(word, ()), *self.groups.get(word, ()))}
        return out

    def temporary(self, shape, place):
        """A name for the time of one statement. The EV3 has room for 200 lists, so later ones use it again."""
        key = place.function.name if place.function else self.stack, "row" if shape in LISTS else "table"
        number = self.busy.get(key, 0)
        self.busy[key] = number + 1
        if (*key, number) not in self.spare:
            self.spare[(*key, number)] = self.fresh("vector" if shape in LISTS else "matrix")
        return self.register(self.spare[(*key, number)], shape)

    def held(self, n, place):
        """The name of a list, a table, a dictionary or an array, after steps that work it out if needed."""
        name, shape = self.any_name(n, place), self.shape(n)
        if name:
            return name
        if shape == "list":
            return self.named(n, place)
        self.no_mix(n, shape)
        if self.before is None:
            self.store_first()
        name = self.temporary(shape, place) if shape in ARRAYS else self.register(self.fresh(
            "set" if shape == "set" else "table"), shape, self.holds_pairs(n))
        self.prepare(*self.make(name, n, place, shape))
        return name

    def no_mix(self, n, shape):
        if shape == "mixed":
            name = ast.unparse(n)
            refuse(n, f"Keep one kind of list in {name}", "ShapeMixed", name=name)

    # A row of Python and its copy on the EV3

    def touches(self, n, key, cells=False):
        """Does this code change a list itself, or with cells the items inside the rows of a table?"""
        def same(x):
            return isinstance(x, ast.Name) and self.key(x) == key

        for x in ast.walk(n):
            if isinstance(x, ast.Subscript) and not isinstance(x.ctx, ast.Load):
                if same(x.value) and (not cells or isinstance(x.slice, ast.Tuple) and self.shape(x.value) in TABLES) or isinstance(
                        x.value, ast.Subscript) and same(x.value.value):
                    return True
            elif isinstance(x, ast.AugAssign) and isinstance(x.target, ast.Subscript) and same(
                    x.target.value) and self.shape(x.target.value) == "groups":
                return True
            elif isinstance(x, ast.AugAssign) and same(x.target) and (not cells or self.shape(x.target) in ARRAYS):
                return True
            elif isinstance(x, ast.Call):
                f = x.func
                if isinstance(f, ast.Attribute) and f.attr in CHANGING and isinstance(
                        f.value, ast.Subscript) and same(f.value.value):        # g[key].append(x)
                    return True
                if not cells and isinstance(f, ast.Attribute) and f.attr in CHANGING and same(f.value) or isinstance(
                        f, (ast.Name, ast.Attribute)) and getattr(f, "id", getattr(f, "attr", None)) == "shuffle" and (
                        any(map(same, x.args))):
                    return True
                if isinstance(f, ast.Name) and f.id in self.functions:
                    writes, inputs = self.effect(f.id)[1], [a.arg for a in self.functions[f.id].args.args]
                    if key in writes or any(same(v) and f".{name}" in writes for name, v in [
                            *zip(inputs, x.args), *((k.arg, k.value) for k in x.keywords)]):
                        return True
        return False

    def differs(self, row, table, after, inside=(), twice=False):
        """Could Python see a change that the EV3 misses, because it works with a copy of a row?

        row and table are the keys of two names. Python lets them share the row until row gets a new
        value. Look at the statements inside a loop, then at those that follow the statement. With
        twice, look for another statement that puts the same row in a table."""
        state = {"changed": twice}

        def binds(n):
            targets = n.targets if isinstance(n, ast.Assign) else [n.target] if isinstance(
                n, (ast.For, ast.AnnAssign)) else ()
            return any(isinstance(x, ast.Name) and self.key(x) == row for t in targets for x in (
                t.elts if isinstance(t, (ast.Tuple, ast.List)) else [t]))

        def reads(n):
            return len(self.placed(n, row)) > 0 if twice else any(
                isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and self.key(x) == row for x in ast.walk(n))

        def scan(body):
            """bad, bound if row has a new value now, or open."""
            for n in body:
                parts = [getattr(n, field, []) for field in ("body", "orelse")]
                if isinstance(n, (ast.For, ast.While)):
                    if not binds(n) and "bad" in (scan(n.body), scan(n.body)):
                        return "bad"
                elif isinstance(n, ast.If):
                    found = [scan(part) for part in parts]
                    if "bad" in found:
                        return "bad"
                    if found == ["bound", "bound"]:
                        return "bound"
                elif self.touches(n, row) or state["changed"] and reads(n):
                    return "bad"
                else:
                    state["changed"] |= self.touches(n, table, cells=True)
                if binds(n) and not isinstance(n, ast.For):
                    return "bound"
            return "open"

        # Something else that runs in between can change a name of the whole lesson.
        if isinstance(row, str) and any(row in self.effect(name)[1] for name in self.functions):
            return True
        found = scan(inside)
        if found == "bad":
            return True
        for around, body, at in self.following(after):
            found = scan(body[at + 1:])
            if found == "open" and isinstance(around, (ast.For, ast.While)):
                if not binds(around):
                    found = scan(body[:at + 1] if at or twice else [])
                    found = "open" if found == "bound" else found
            if found != "open":
                return found == "bad"
        return False

    def resized(self, n, source, code):
        """for row in m: … m.pop(): Python looks at the length again in each round, the EV3 does not."""
        source = source.func.value if attribute(source, "items", "keys", "values") else source
        row = source.func.value if getattr(source, "row", False) else None
        if isinstance(row, ast.Subscript) and isinstance(row.value, ast.Name) and self.shape(row.value) == "groups":
            if any(self.touches(b, self.key(row.value), cells=True) for b in code):
                refuse(n, "Do not make a list longer or shorter while going through it", "LoopResize",
                       name=ast.unparse(row))
            return
        if not isinstance(source, ast.Name) or self.shape(source) not in (*TABLES, "dict", "set", "groups"):
            return
        key = self.key(source)

        def same(x):
            return isinstance(x, ast.Name) and self.key(x) == key

        for x in (x for b in code for x in ast.walk(b)):
            if same(x) and not isinstance(x.ctx, ast.Load) and self.shape(x) not in ARRAYS or isinstance(
                    x, ast.Delete) and any(isinstance(t, ast.Subscript) and same(t.value) for t in x.targets) or (
                    isinstance(x, ast.Call) and (attribute(x, *CHANGING) and same(x.func.value) or isinstance(
                        x.func, ast.Name) and x.func.id in self.functions and self.touches(x, key))):
                refuse(n, "Do not make a list longer or shorter while going through it", "LoopResize", name=source.id)

    def following(self, n):
        """The places after a statement, from the inside out."""
        while id(n) in self.home:
            around, body = self.home[id(n)]
            yield around, body, next(i for i, x in enumerate(body) if x is n)
            if isinstance(around, (ast.FunctionDef, ast.Module, ast.With)):
                return
            n = around

    def own_row(self, x):
        """m.append(row) and m[i] = row: refuse it if Python could change the row and the table at once."""
        table, shape = self.receiver()
        if shape == "matrix":
            return              # np.array() copies its rows
        if isinstance(x, ast.Name):
            key = self.key(x)
            shared = len(self.placed(self.now, key)) > 1 or self.differs(key, table, self.now, twice=True) or any(
                isinstance(n, ast.For) and self.shape(n.iter) == "table" or self.borrowed(getattr(n, "value", None))
                for n in self.assigned.get(key, ()))
            if self.differs(key, table, self.now) or shared and any(
                    self.touches(b, name, cells=True) for b in self.body for name in self.shapes
                    if self.shapes[name] in ("table", "groups")):
                refuse(x, "Copy the row with list()", "RowCopy", name=x.id)
        elif self.borrowed(x) and not self.stays(x):
            self.rows_together(x, {table, self.key(self.lender(x))})
        for source in self.lent(x):
            self.rows_together(x, {table, self.key(source)})

    def placed(self, n, row):
        """Where a statement makes a list with this name the row of a table."""
        found = []
        for x in ast.walk(n):
            found += x.elts if isinstance(x, (ast.List, ast.Tuple)) else x.values if isinstance(
                x, ast.Dict) else [x.value] if isinstance(x, ast.DictComp) else x.args if attribute(x, "append") else [
                x.value] if isinstance(x, ast.Assign) and isinstance(x.targets[0], ast.Subscript) else []
        return [x for x in found if isinstance(x, ast.Name) and isinstance(x.ctx, ast.Load) and self.key(x) == row]

    def rows_together(self, x, tables):
        """Two tables with the same row: refuse it if the lesson changes an item in one of them."""
        if any(self.touches(b, key, cells=True) for b in self.body for key in tables):
            refuse(x, "Copy the row with list()", "RowCopy", name=ast.unparse(getattr(x, "func", x).value if getattr(
                x, "row", False) else x))

    def lender(self, x):
        """The name of the table that a row belongs to: m[i], or g.get(key, []). The row of m.pop() is free."""
        if attribute(x, "get") and self.shape(x.func.value) == "groups":
            name = x.func.value
        elif getattr(x, "row", False) and isinstance(x.func.value, ast.Subscript):
            name = x.func.value.value
        else:
            return None
        return name if isinstance(name, ast.Name) else None

    def borrowed(self, x):
        return self.lender(x) is not None

    def stays(self, x):
        """g[key] = g.get(key, []) gives a row back to its own place."""
        target = self.now.targets[0] if isinstance(self.now, ast.Assign) else None
        key = x.args[0] if x.func.attr == "get" and x.args else getattr(x.func.value, "slice", None)
        return isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name) and self.key(
            target.value) == self.key(self.lender(x)) and isinstance(key, (ast.Name, ast.Constant)) and ast.dump(
            key) == ast.dump(target.slice)

    def shared_row(self, value, target):
        """row = m[i] or N = M.T: refuse it if the copy could be told from the row."""
        source = value.func.value if getattr(value, "row", False) else value
        if self.borrowed(value) or isinstance(source, ast.Attribute) and isinstance(source.value, ast.Name):
            if self.differs(self.key(target), self.key(self.lender(value) or source.value), self.now):
                if self.shape(value) in ARRAYS:
                    refuse(value, "Use copy()", "ArrayCopy", name=ast.unparse(source))
                refuse(value, "Copy the row with list()", "RowCopy", name=ast.unparse(source))

    def same_as_copy(self, value, target, place):
        """p = goal, two names for one list: is a copy just as good, because no list with these names ever changes?"""
        if not isinstance(value, ast.Name) or not self.list_name(value, place) or self.shape(target) not in (None, "list"):
            return False
        key, body = self.key(value), [x for b in self.body for x in ast.walk(b)]
        if any(isinstance(x, ast.arg) for x in self.assigned.get(key, ())) or any(
                self.touches(b, k) for b in self.body for k in (key, self.key(target))):
            return False
        return self.fixed_pair(key, body) or not any(self.touches(b, k, cells=True) for b in self.body for k in {
            self.key(x) for x in body if isinstance(x, ast.Name) and self.shape(x) in ("table", "groups")})

    def fixed_pair(self, key, body):
        """Does this name only ever get a tuple that is written out? Python never changes one."""
        values = []
        for x in body:
            for t in x.targets if isinstance(x, ast.Assign) else ():
                several = isinstance(t, (ast.Tuple, ast.List)) and isinstance(x.value, ast.Tuple) and len(t.elts) == len(
                    x.value.elts)
                values += [(a, v) for a, v in (zip(t.elts, x.value.elts) if several else [(t, x.value)])]
        given = [v for t, v in values if isinstance(t, ast.Name) and self.key(t) == key]
        return len(given) == len(self.assigned.get(key, ())) > 0 and all(isinstance(v, ast.Tuple) for v in given)

    def lent(self, value, number=None):
        """The names of tables that a function gives a row of: def f(m): return m[0]"""
        found = []
        if isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in self.functions:
            fn = self.functions[value.func.id]
            inputs = dict(zip((a.arg for a in fn.args.args), value.args), **{k.arg: k.value for k in value.keywords})
            for x in (r.value for r in returns(fn)):
                x = x.elts[number] if number is not None and isinstance(x, ast.Tuple) else x
                if self.borrowed(x):
                    name = self.lender(x)
                    source = inputs.get(name.id, None if self.own_name(fn, name.id) else name)
                    found += [source] if isinstance(source, ast.Name) else []
        return found

    def given_back(self, value, targets):
        """t = f(m), where f gives back m itself: refuse it if the copy could be told from m."""
        if not (isinstance(value, ast.Call) and isinstance(value.func, ast.Name) and value.func.id in self.functions):
            return
        fn = self.functions[value.func.id]
        inputs = dict(zip((a.arg for a in fn.args.args), value.args), **{k.arg: k.value for k in value.keywords})
        for target, number in targets:
            for source in self.lent(value, number) if isinstance(target, ast.Name) else ():
                if any(self.touches(b, self.key(target)) or self.touches(b, self.key(source), cells=True)
                       for b in self.body):
                    refuse(value, "Make a copy in the function", "GivenBack", name=fn.name, list=source.id)
            for x in (r.value for r in returns(fn) if r.value is not None):
                x = x.elts[number] if number is not None and isinstance(x, ast.Tuple) else x
                if not isinstance(x, ast.Name) or self.shape(x) in (None, "list") or not isinstance(target, ast.Name):
                    continue
                if x.id not in inputs and self.own_name(fn, x.id):
                    continue
                source = inputs.get(x.id, x)
                if isinstance(source, ast.Name) and self.key(source) != self.key(target) and any(
                        self.touches(b, self.key(v)) for b in self.body for v in (source, target)):
                    refuse(value, "Make a copy in the function", "GivenBack", name=fn.name, list=x.id)

    # Steps that make a table, a dictionary or an array

    def make(self, name, n, place, shape):
        """Steps that give a name its new content."""
        if shape in LISTS:
            return self.fill(name, n, place)
        fill = {"dict": self.fill_dict, "set": self.fill_set, "groups": self.fill_groups, "table": self.fill_table,
                "matrix": self.fill_array}.get(shape)
        if fill is None:
            refuse(n, "Use a list", "ListUse", name=ast.unparse(n)[:40])
        return self.from_part(n, fill(name, n, place))

    def answered(self, call, shape=None):
        """The table, dictionary or array that a function gives back."""
        given = self.answers[call.func.id]
        if shape not in (None, given):
            refuse(call, f"Keep one kind of list in {call.func.id}", "ShapeMixed", name=call.func.id)
        return self.register(self.answer_name(call.func.id, "list"), given, call.func.id in self.pairing)

    def copy_steps(self, name, source, shape):
        if shape == "set":
            return [node("delete_all", name), *self.copied(name, source)]
        if shape in ("dict", "groups"):
            names = self.dicts if shape == "dict" else self.groups
            return [step for to, x in zip(names[name], names[source]) for step in (
                node("delete_all", to), *self.copied(to, x))]
        return [node("copy_array", source, name)]

    def uses(self, n, name, place):
        """Does this expression, or a function that it calls, need the old content of a name?"""
        calls = {x.func.id for x in ast.walk(n) if isinstance(x, ast.Call) and isinstance(x.func, ast.Name)}
        return any(name in part for f in calls & set(self.functions) for part in self.effect(f)) or any(
            isinstance(x, ast.Name) and self.any_name(x, place) == name for x in ast.walk(n))

    def aside(self, name, n, place, shape):
        """The new content is made from the old, so finish it under another name first."""
        other = self.temporary(shape, place) if shape in ARRAYS else self.register(
            self.fresh("new_table"), shape, self.keys_of(name) in self.pair_lists)
        return [*self.make(other, n, place, shape), *self.copy_steps(name, other, shape)]

    def fill_table(self, name, n, place, clear=True):
        if clear and self.uses(n, name, place):
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and self.table_name(n.left, place) == name:
                return self.fill_table(name, n.right, place, False)
            return self.aside(name, n, place, "table")
        out = [node("delete_all", name)] if clear else []
        source = n.args[0] if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in (
            "list", "sorted") and n.func.id not in self.functions and n.args else n
        if getattr(n, "keyed", False) and isinstance(n.func, ast.Name):
            return self.fill_ranked(name, n, place, clear)
        if self.is_codes(source):
            codes = self.codes(source, place)
            if source is not n and n.func.id == "sorted":
                order = self.fresh("sorted_pairs")
                self.lists.add(order)
                out = [node("delete_all", order), *self.copied(order, codes), node(
                    "sort", order, self.descending(n)), *out]
                codes = order
            return out + self.rows_of_pairs(name, codes)
        if source is not n and n.func.id == "sorted":
            refuse(n, "Sort the rows by a number", "SortKey")
        if isinstance(n, (ast.List, ast.Tuple)):
            if len({len(x.elts) for x in n.elts if isinstance(x, (ast.List, ast.Tuple))}) > 1:
                refuse(n, "Give each row the same number of items", "RowLength")
            for x in n.elts:
                out += self.add_row(name, x, place)
            return out
        if isinstance(n, (ast.ListComp, ast.GeneratorExp)):
            if isinstance(n.elt, ast.Name) and self.receiver()[1] != "matrix":      # [row for row in m if row[0]]
                sources = {self.key(x) for g in n.generators for x in ast.walk(g.iter)
                           if isinstance(x, ast.Name) and self.shape(x) == "table"}
                if n.elt.id in {x.id for g in n.generators for x in ast.walk(g.target) if isinstance(x, ast.Name)}:
                    self.rows_together(n.elt, {self.receiver()[0], *sources} if sources else ())
            return out + self.comprehension(name, n, place, lambda within: self.add_row(name, n.elt, within))
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Mult):
            refuse(n, "Every row would be the same list", "TableTimes")
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add) and self.shape(n.left) == self.shape(
                n.right) == "table":
            return out + self.fill_table(name, n.left, place, False) + self.fill_table(name, n.right, place, False)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in self.functions:
            step = self.apply(n, place, False)
            return [step, *self.copy_steps(name, self.answered(n), "table")]
        if isinstance(n, ast.Subscript):
            refuse(n, "Use one row at a time", "Slice")
        if getattr(n, "whole", False):
            return [node("copy_array", self.table_name(n.func.value, place), name)]
        refuse(n, "Copy each row", "TableCopy", name=ast.unparse(n.func.value if attribute(n, "copy") else n.args[0]
                                                                if isinstance(n, ast.Call) and n.args else n))

    def add_row(self, name, x, place):
        """Steps that put one more row in a table."""
        shape = self.shape(x)
        if shape in TABLES or shape in ("dict", "set", "groups"):
            refuse(x, "Put numbers or text in the rows", "ListNested")
        if shape is None:
            refuse(x, "Every row of a table is a list", "TableRow")
        row = self.list_name(x, place)
        self.own_row(x)
        if row:
            return [node("add_row", row, name)]
        ready = len(self.before or ())
        kept = self.fresh("row")
        self.lists.add(kept)
        steps = self.fill(kept, x, place)
        prepared = self.before[ready:] if self.before else []
        del (self.before or [])[ready:]
        return [*prepared, *steps, node("add_row", kept, name)]

    # Dictionaries

    def simple(self, n, place):
        """A value that can be used twice."""
        v = self.expr(n, place) if isinstance(n, ast.AST) else n
        return node("variable", self.keep(v)) if isinstance(v, dict) and v["op"] != "variable" else v

    def plain_value(self, n, v):
        if self.shape(v) is not None:
            refuse(v, "Put numbers or text in the dictionary", "DictValue")
        return v

    def put(self, name, key, value):
        """Steps for d[key] = value. Both can be used twice."""
        keys, values = self.dicts[name]
        return node("if_else", node("contains", key, keys),
                    body=[node("replace", node("find", key, keys), values, value)],
                    otherwise=[node("append", value, values), node("append", key, keys)])

    def look(self, name, key):
        keys, values = self.dicts[name]
        return node("item", node("find", key, keys), values)

    def forget(self, name, key):
        keys, values = self.dicts[name]
        at = self.fresh("item_number")
        return [node("set", at, node("find", key, keys)), node("delete", node("variable", at), keys),
                node("delete", node("variable", at), values)]

    def fill_dict(self, name, n, place, clear=True):
        if clear and self.uses(n, name, place):
            return self.aside(name, n, place, "dict")
        keys, values = self.dicts[name]
        out = [node("delete_all", keys), node("delete_all", values)] if clear else []
        if isinstance(n, ast.Dict):
            if None in n.keys:
                refuse(n, "Use dictionary items", "Absent", name="**")
            for v in n.values:
                self.plain_value(n, v)
            if clear and self.all_different(n.keys):
                for k, v in zip(n.keys, n.values):
                    out += [node("append", self.as_key(k, name, place), keys), node("append", self.expr(v, place), values)]
                return out
            for k, v in zip(n.keys, n.values):
                key = self.simple(self.as_key(k, name, place), place)   # here Python works out the key first
                out.append(self.put(name, key, self.simple(v, place)))
            return out
        if isinstance(n, ast.DictComp):
            self.plain_value(n, n.value)

            def one(within):
                key = self.simple(self.as_key(n.key, name, within), within)
                return [self.put(name, key, self.simple(n.value, within))]

            return out + self.comprehension(name, n, place, one)
        if self.dict_name(n, place):
            return self.copy_steps(name, self.dict_name(n, place), "dict")
        if attribute(n, "copy") and self.dict_name(n.func.value, place):
            return self.copy_steps(name, self.dict_name(n.func.value, place), "dict")
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in self.functions:
                step = self.apply(n, place, False)
                return [step, *self.copy_steps(name, self.answered(n, "dict"), "dict")]
            if n.func.id == "dict" and not n.args:
                return out + [node("append", x, to) for k in n.keywords if k.arg for x, to in (
                    (k.arg, keys), (self.expr(self.plain_value(n, k.value), place), values))]
            if n.func.id == "dict" and len(n.args) == 1 and self.dict_name(n.args[0], place):
                return self.copy_steps(name, self.dict_name(n.args[0], place), "dict")
        refuse(n, "Write the dictionary with { }", "DictMake", name=ast.unparse(n)[:40])

    def dict_method(self, n, place, target=None):
        """d.pop(key), d.clear() and d.update({...}) as steps."""
        name, op, args = self.dict_name(n.func.value, place), n.func.attr, n.args
        if op == "clear" and not args:
            return [node("delete_all", x) for x in self.dicts[name]]
        if op == "update" and len(args) == 1 and not n.keywords and isinstance(args[0], ast.Dict):
            return self.fill_dict(name, args[0], place, False)
        if op == "pop" and len(args) == 1 and not n.keywords:
            key = self.simple(self.as_key(args[0], name, place), place)
            return [*([node("set", target, self.look(name, key))] if target else []), *self.forget(name, key)]
        refuse(n, f"Unsupported dictionary method: {op}", "DictMethod", name=op)

    def dict_value(self, n, place):
        """d.get(key, 0) as a value."""
        name, op, args = self.dict_name(n.func.value, place), n.func.attr, n.args
        if op == "get" and len(args) in (1, 2) and not n.keywords:
            key = self.as_key(args[0], name, place)
            if isinstance(key, dict) and self.before is not None:
                key = self.simple(key, place)
            key = self.once(key, "key")
            return node("choose", node("contains", key, self.dicts[name][0]), self.look(name, key),
                        self.once(self.expr(self.plain_value(n, args[1]), place), "value") if len(
                            args) == 2 else node("nothing"))
        if op == "get":
            refuse(n, "Give get a second value", "DictGet", name=ast.unparse(args[0]) if args else "key")
        if op == "pop":
            kept = self.fresh("item")
            steps = self.dict_method(n, place, kept)
            self.paired[id(steps[-2])] = steps[-2]      # the key and the value go together
            self.places[id(steps[-1])] = steps[-1], n, set(self.dicts[name]), set(self.dicts[name])
            self.prepare(*steps)
            return node("variable", kept)
        refuse(n, f"Unsupported dictionary method: {op}", "DictMethod", name=op)

    # Tables

    def cell(self, n, place):
        """The row, the column and the name of m[i][j], or of M[i, j]. None if it is something else."""
        if not isinstance(n, ast.Subscript):
            return None
        if isinstance(n.slice, ast.Tuple) and self.shape(n.value) in TABLES:
            if self.shape(n.value) == "table":
                refuse(n, "Write m[i][j]", "TableIndex", name=ast.unparse(n.value))
            if len(n.slice.elts) != 2 or any(isinstance(x, ast.Slice) for x in n.slice.elts):
                refuse(n, "Use one item at a time", "Slice")
            table, (row, column) = n.value, n.slice.elts
        elif rowwise(n) and rowwise(n.value) and self.shape(n.value.value) in TABLES:
            table, row, column = n.value.value, n.value.slice, n.slice
        else:
            return None
        name = self.held(table, place)
        row = self.item_number(row, name, place)
        return row, self.item_number(column, name, place, node("columns", row, name)), name

    def table_method(self, n, place):
        """m.append([1, 2]) and its relatives."""
        name, op, args = self.table_name(n.func.value, place), n.func.attr, n.args
        if op == "sort" and self.shape(n.func.value) == "table":
            if not getattr(n, "keyed", False):
                refuse(n, "Sort the rows by a number", "SortKey")
            return self.fill_ranked(name, n, place)
        if self.shape(n.func.value) == "table" and not n.keywords:
            if op == "append" and len(args) == 1:
                return self.add_row(name, args[0], place)
            if op == "clear" and not args:
                return [node("delete_all", name)]
            if op == "extend" and len(args) == 1:
                return self.more_rows(name, args[0], place)
            if op == "remove" and len(args) == 1 and self.shape(args[0]) == "list":
                found, at = self.row_found(args[0], n.func.value, place)
                return [node("delete_row", node("choose", node("equal", found, 1), at, 0), name)]
            if op == "reverse" and not args:
                other, at = self.register(self.fresh("new_table"), "table"), self.fresh("row_number")
                row = self.register(self.fresh("row"), "list")
                here = node("variable", at)
                return [node("copy_array", name, other), node("delete_all", name), node("set", at, node(
                    "plus", node("size", other), 1)), node("repeat", node("size", other), body=[
                        node("change", at, -1), node("row", here, other, row), node("add_row", row, name)])]
            if op == "pop" and len(args) < 2:
                where = self.item_number(args[0], name, place) if args else node("size", name)
                return [node("delete_row", where, name)]
        refuse(n, f"Unsupported list method: {op}", "TableMethod", name=op)

    def more_rows(self, name, n, place):
        if self.shape(n) != "table":
            refuse(n, "Every row of a table is a list", "TableRow")
        return self.fill_table(name, n, place, False)

    def row_steps(self, name, n, place):
        """Steps that take one row out of a table: m[i].copy() or m.pop(i).copy()"""
        source = n.func.value
        group = self.group_row(source, place)
        if group:
            at, _, _ = self.group_at(group[0], self.as_key(group[1], group[0], place))
            return self.group_copy(name, group[0], at)
        if attribute(source, "pop"):
            table = self.table_name(source.func.value, place)
            if table is None:
                refuse(n, "Use a list with a name", "ListUse", name=ast.unparse(source.func.value))
            *_, last = self.table_method(source, place)
            return [node("row", last["args"][0], table, name), last]
        table = self.held(source.value, place)
        return [node("row", self.item_number(source.slice, table, place), table, name)]

    # numpy

    def fill_array(self, name, n, place):
        """Steps that work out a vector or a matrix."""
        shape = "matrix" if name in self.tables else "vector"

        def result(op, *args):
            """A step whose result must not overwrite what it still reads."""
            to = self.temporary(shape, place) if name in args else name
            if op == "solve":
                args = *args, self.temporary("matrix", place)
            return [node(op, *args, to), *([node("copy_array", to, name)] if to != name else [])]

        if isinstance(n, ast.Subscript):
            refuse(n, "Use one item at a time", "Slice")
        if isinstance(n, ast.Name):         # return P
            return [node("copy_array", self.any_name(n, place), name)]
        if isinstance(n, ast.UnaryOp):
            return [node("spread", "multiply", self.held(n.operand, place), -1, name)]
        if isinstance(n, ast.BinOp) and isinstance(n.op, ast.MatMult):
            return result("matmul", self.held(n.left, place), self.held(n.right, place))
        if isinstance(n, ast.BinOp):
            return self.elementwise(name, n, place)
        if isinstance(n, ast.Attribute):
            return self.turned(name, n.value, place, result)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in self.functions:
            step = self.apply(n, place, False)
            return [step, node("copy_array", self.answered(n), name)]
        what = self.numpy(n.func) if isinstance(n, ast.Call) else None
        if what is None and attribute(n, "copy", "transpose", "dot"):
            inside, op = n.func.value, n.func.attr
            if op == "copy":
                return [node("copy_array", self.held(inside, place), name)]
            if op == "transpose":
                return self.turned(name, inside, place, result)
            return result("matmul", self.held(inside, place), self.held(n.args[0], place))
        if what in ("array", "asarray"):
            return self.array(name, n, place, shape)
        args = n.args if isinstance(n, ast.Call) else []
        if what in ("zeros", "ones", "full") and len(args) == 1 + (what == "full"):
            value = self.arithmetic(args[1], place) if what == "full" else int(what == "ones")
            size = args[0]
            if shape == "vector":
                size = size.elts[0] if isinstance(size, (ast.Tuple, ast.List)) and len(size.elts) == 1 else size
                return [node("delete_all", name), node("repeat", self.expr(size, place), body=[
                    node("append", value, name)])]
            if isinstance(size, ast.Attribute):
                sizes = self.outline(self.held(size.value, place))
            else:
                sizes = [self.expr(x, place) for x in size.elts]
            return [node("full", value, *sizes, name)]
        if what in ("eye", "identity") and len(args) == 1:
            return [node("identity", self.expr(args[0], place), name)]
        if what == "transpose" and len(args) == 1:
            return self.turned(name, args[0], place, result)
        if what in ("dot", "matmul") and len(args) == 2:
            return result("matmul", *(self.held(x, place) for x in args))
        if what == "linalg.solve" and len(args) == 2:
            return result("solve", *(self.held(x, place) for x in args))
        if what == "linalg.inv" and len(args) == 1:
            source = self.held(args[0], place)
            one = self.temporary("matrix", place)
            return [node("identity", node("size", source), one), *result("solve", source, one)]
        if what and what not in NUMPY:
            refuse(n, f"The EV3 has no numpy.{what}", "NoFunction", name=f"numpy.{what}")
        refuse(n, f"Check the inputs for {what}", "Inputs", name=what or ast.unparse(n)[:40])

    def turned(self, name, source, place, result):
        held = self.held(source, place)
        # A vector has no other side. numpy leaves it as it is, too.
        return result("transpose", held) if held in self.tables else [node("copy_array", held, name)]

    @staticmethod
    def outline(name):
        return node("size", name), node("columns", 1, name)

    def array(self, name, n, place, shape):
        """np.array([[1, 2], [3, 4]])"""
        if len(n.args) != 1 or any(k.arg != "dtype" or ast.unparse(k.value) not in (
                "float", "'float'", "np.float64", "np.float32", "numpy.float64", "numpy.float32") for k in n.keywords):
            refuse(n, "Check the inputs for array", "Inputs", name="array")
        source = n.args[0]
        held = self.any_name(source, place)
        if held:
            return [node("copy_array", held, name)]
        if self.uses(source, name, place):
            other = self.temporary(shape, place)
            return [*self.array(other, n, place, shape), node("copy_array", other, name)]
        if self.shape(source) in ARRAYS:
            return self.make(name, source, place, shape)
        return self.fill(name, source, place) if shape == "vector" else self.fill_table(name, source, place)

    def elementwise(self, name, n, place):
        operation = ELEMENTWISE.get(type(n.op))
        a, b = self.shape(n.left), self.shape(n.right)
        if operation is None or a is not None and b is not None and (
                operation == "power" or (a in TABLES) != (b in TABLES)):
            refuse(n, "These two arrays do not go together", "ArrayTogether")
        if a is not None and b is not None:
            return [node("combine", operation, self.held(n.left, place), self.held(n.right, place), name)]
        if a is not None:
            held = self.held(n.left, place)
            return [node("spread", operation, held, self.arithmetic(n.right, place), name)]
        value, held = self.arithmetic(n.left, place), self.held(n.right, place)
        if operation == "power":
            refuse(n, "These two arrays do not go together", "ArrayTogether")
        return [node("spread", {"minus": "from", "divide": "into"}.get(operation, operation), held, value, name)]

    def fold(self, n, op, source, place):
        """The sum, the mean, the smallest or the largest number of an array."""
        if self.shape(source) not in ("list", "table", *ARRAYS):
            refuse(n, f"Give {op} a list", "ListUse", name=op)
        name = self.held(source, place)
        out = node(FOLDS[op], name)
        if op != "mean":
            return out
        return node("divide", out, node("multiply", *self.outline(name)) if name in self.tables else node("size", name))

    def numpy_value(self, n, what, place):
        """A numpy function that gives one number."""
        args = n.args
        if what in FOLDS and len(args) == 1 and not n.keywords:
            return self.fold(n, what, args[0], place)
        if what in ("dot", "matmul") and len(args) == 2:
            return node("dot", *(self.held(x, place) for x in args))
        if what == "linalg.norm" and len(args) == 1 and self.shape(args[0]) is not None:
            name = self.held(args[0], place)
            return node("math", "sqrt", node("dot", name, name))
        if what in SCALAR:
            if any(self.shape(x) is not None for x in args):
                refuse(n, f"{what} works on one number", "ArrayFunction", name=what)
            return self.imported_call(n, ("math", SCALAR[what]), place)
        if what not in NUMPY:
            refuse(n, f"The EV3 has no numpy.{what}", "NoFunction", name=f"numpy.{what}")
        refuse(n, f"Check the inputs for {what}", "Inputs", name=what)

    def array_value(self, n, place):
        """v.sum() and its relatives, or None."""
        op, source = n.func.attr, n.func.value
        if op in ("sum", "mean", "min", "max") and not n.args and not n.keywords:
            return self.fold(n, op, source, place)
        if op == "dot" and len(n.args) == 1:
            return node("dot", self.held(source, place), self.held(n.args[0], place))
        refuse(n, f"Arrays on the EV3 cannot do {op}", "ArrayMethod", name=op)
