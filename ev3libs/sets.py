"""Read sets, dictionaries of lists, letters and small functions, for reader.Reader.

    set       {1, 2}              a list on the EV3 in which every item stands once
    groups    {"a": [1, 2]}       three lists: the keys, where the list of each key begins, and all items

g[key] is a copy of the list on the EV3, as with the rows of a table, see tables.py.
"""

import ast

from .steps import node, refuse, returns

SET_OPERATORS = {ast.BitOr: "union", ast.BitAnd: "intersection", ast.Sub: "difference",
                 ast.BitXor: "symmetric_difference"}
JOINING = tuple(SET_OPERATORS.values())
COMPARING = {"issubset": ast.LtE, "issuperset": ast.GtE, "isdisjoint": None}
ROW_METHODS = ("append", "clear", "extend", "insert", "pop", "remove", "reverse", "sort")
WHOLE = {ast.BitAnd: "and", ast.BitOr: "or", ast.BitXor: "xor"}
# These steps can fail, so they must not run where Python skips them.
RISKY = {"find", "divide", "mod", "letter", "power", "math", "random", "lowest", "highest", "power_mod", "cell",
         "columns", "dot"}


def is_none(n):
    return isinstance(n, ast.Constant) and n.value is None


class Sets:
    # Text

    def find_texts(self, tree):
        """Which names hold text, and which lists hold only text."""
        self.texts, self.wordy, self.speaking = set(), set(), set()
        calls = {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in self.functions:
                fn = self.functions[n.func.id]
                for name, v in [*zip([a.arg for a in fn.args.args], n.args), *((k.arg, k.value) for k in n.keywords)]:
                    calls.setdefault((fn.name, name), []).append(v)
        size = None
        while size != (size := (len(self.texts), len(self.wordy), len(self.speaking))):
            for n in ast.walk(tree):
                if isinstance(n, ast.Assign):
                    for t in n.targets:
                        self.tell(t, n.value)
                elif isinstance(n, (ast.For, ast.comprehension)):
                    self.tell_items(n.target, n.iter)
                elif isinstance(n, ast.Subscript):
                    n.letters = self.is_text(n.value)       # s[1:3] is a text and no list
            for name, fn in self.functions.items():
                values = [r.value for r in returns(fn) if not (r.value is None or is_none(r.value))]
                if values and all(map(self.is_text, values)):
                    self.speaking.add(name)
            self.texts.update(key for key, given in calls.items() if all(map(self.is_text, given)))
            self.wordy.update(key for key, given in calls.items() if all(map(self.is_wordy, given)))

    def tell(self, target, value):
        if isinstance(target, ast.Name):
            if self.is_text(value):
                self.texts.add(self.key(target))
            if self.is_wordy(value):
                self.wordy.add(self.key(target))
        elif isinstance(target, (ast.Tuple, ast.List)):
            for i, t in enumerate(target.elts):
                if isinstance(value, (ast.Tuple, ast.List)) and i < len(value.elts):
                    self.tell(t, value.elts[i])
                elif isinstance(t, ast.Name) and self.is_wordy(value):
                    self.texts.add(self.key(t))

    def tell_items(self, target, source):
        call = source.func.id if isinstance(source, ast.Call) and isinstance(source.func, ast.Name) else None
        if call == "enumerate" and source.args and isinstance(target, ast.Tuple) and len(target.elts) == 2:
            self.tell_items(target.elts[1], source.args[0])
        elif call == "zip" and isinstance(target, ast.Tuple):
            for t, v in zip(target.elts, source.args):
                self.tell_items(t, v)
        elif isinstance(target, ast.Name) and (self.is_text(source) or self.is_wordy(source)):
            self.texts.add(self.key(target))

    def is_wordy(self, n):
        """Is this certainly a list of texts?"""
        if isinstance(n, ast.Name):
            return self.key(n) in self.wordy
        if isinstance(n, (ast.List, ast.Tuple, ast.Set)):
            return bool(n.elts) and all(map(self.is_text, n.elts))
        if isinstance(n, (ast.ListComp, ast.GeneratorExp, ast.SetComp)):
            return self.is_text(n.elt)
        if isinstance(n, ast.Subscript):
            return isinstance(n.slice, ast.Slice) and self.is_wordy(n.value)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            return n.func.attr == "split" or n.func.attr == "copy" and self.is_wordy(n.func.value)
        return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in (
            "list", "reversed", "set", "sorted") and len(n.args) == 1 and (
            self.is_wordy(n.args[0]) or self.is_text(n.args[0]))

    def spoken(self, n, place):
        """A text that can be used more than once."""
        v = self.expr(n, place)
        return self.simple(v, place) if isinstance(v, dict) else v

    def letters(self, n, place):
        """s[1] or s[1:3]"""
        text = self.spoken(n.value, place)
        size = node("length", text)
        if not isinstance(n.slice, ast.Slice):
            return node("letter", self.item_number(n.slice, None, place, size), text)
        if n.slice.step is not None:
            refuse(n, "Use a slice without a step", "Slice")
        first, last = (None if x is None else self.item_number(x, None, place, size)
                       for x in (n.slice.lower, n.slice.upper))
        return node("part", text, 1 if first is None else first, size if last is None else self.one_less(last))

    @staticmethod
    def one_less(v):
        return node("minus", v, 1) if isinstance(v, dict) else v - 1

    def each_letter(self, n, target, source, number, start, backwards, place, read):
        """for letter in word"""
        text = self.expr(source, place)
        text = node("variable", self.keep(text)) if isinstance(text, dict) else text
        at = self.fresh("letter_number")
        step = [node("change", at, -1 if backwards else 1),
                node("set", self.single(target, place), node("letter", node("variable", at), text))]
        if number is not None:
            step.append(node("set", self.single(number, place), node("plus", node("minus", node(
                "variable", at), 1), start)))
        size = node("length", text)
        return [node("set", at, node("plus", size, 1) if backwards else 0), node("repeat", size, body=step + read())]

    def split(self, name, n, place):
        """Steps that put the words of a text in a list."""
        args = [k.value for k in n.keywords if k.arg == "sep"] if n.keywords else n.args
        if len(args) > 1 or len(args) < len(n.keywords) or args and not (is_none(args[0]) or isinstance(
                self.word(args[0], place), str) and self.word(args[0], place)):
            refuse(n, "Split at a fixed text", "Inputs", name="split")
        text = self.spoken(n.func.value, place)
        at, size = self.fresh("letter_number"), node("length", text)
        here = node("variable", at)
        if not args or is_none(args[0]):
            word = self.fresh("word")
            found = node("variable", word)
            keep = node("if", node("greater", node("length", found), 0), body=[
                node("append", found, name), node("set", word, "")])
            return [node("set", word, ""), node("set", at, 0), node("repeat", size, body=[
                node("change", at, 1), node("if_else", node("equal", node("letter", here, text), " "), body=[keep],
                                            otherwise=[node("set", word, node("join", found, node(
                                                "letter", here, text)))])]), keep]
        between = self.word(args[0], place)
        begin = self.fresh("word_start")
        first, long = node("variable", begin), len(between)
        return [node("set", begin, 1), node("set", at, 1), node(
            "until", node("greater", here, node("minus", size, long - 1)), body=[node(
                "if_else", node("equal", node("part", text, here, node("plus", here, long - 1)) if long > 1 else node(
                    "letter", here, text), between),
                body=[node("append", node("part", text, first, node("minus", here, 1)), name),
                      node("change", at, long), node("set", begin, here)],
                otherwise=[node("change", at, 1)])]), node("append", node("part", text, first, size), name)]

    # None

    def compared_with_none(self, op, n, place):
        """x is None"""
        if self.any_name(n, place) or self.shape(n) is not None:
            return op in (ast.IsNot, ast.NotEq)         # a list is never None
        out = node("is_none", self.expr(n, place))
        return out if op in (ast.Is, ast.Eq) else node("not", out)

    # Small functions

    def guarded(self, first, read, item, place, skipped):
        """Read the second part of "a and b". Its preparation only runs when Python looks at that part, too."""
        ready = len(self.before or ())
        value = read(item, place)
        more = (self.before or [])[ready:]
        if not any(map(self.risky, more)):
            return first, value
        del self.before[ready:]
        kept = node("variable", self.keep(first)) if isinstance(first, dict) else first
        self.before.append(node("if", node("not", kept) if skipped else kept, body=more))
        return kept, value

    def risky(self, step):
        from .reader import runs, inner
        return runs(step) or any(v["op"] in RISKY or v["op"] == "item" and not (
            isinstance(v["args"][0], dict) and v["args"][0]["op"] == "variable" and v["args"][0]["args"][0] in self.made)
            for v in inner(step)) or any(self.risky(b) for field in ("body", "otherwise") for b in step.get(field, ()))

    def some(self, n, place):
        """any() and all() stop at the first item that settles the answer."""
        first, every = n.args[0], n.func.id == "all"
        flag = self.fresh("found")

        def one(within):
            test = self.truth(first.elt, within)
            return [node("if", node("not", test) if every else test, body=[node("set", flag, 1), node("break")])]

        self.prepare(node("set", flag, 0), *self.comprehension(None, first, place, one, flag))
        return node("equal", node("variable", flag), 0 if every else 1)

    def best(self, n, place):
        """min(names, key=…): the first item with the smallest key."""
        first, name = n.args[0], n.func.id
        g = first.generators[0]
        if self.shape(g.iter) in ("table", "matrix") or not isinstance(g.target, ast.Name) or not self.goes_through(
                g.iter):
            refuse(n, "Go through the numbers of the rows", "KeyRow", name=name)
        found, lowest = self.fresh("best"), self.fresh("best_key")
        self.lists.add(found)

        def one(within):
            key = self.simple(first.elt, within)
            better = node("or", node("equal", node("size", found), 0), node(
                "less" if name == "min" else "greater", key, node("variable", lowest)))
            return [node("if", better, body=[node("set", lowest, key), node("delete_all", found), node(
                "append", node("variable", self.name(g.target, within)), found)])]

        self.prepare(node("delete_all", found), *self.comprehension(None, first, place, one))
        return node("item", 1, found)

    @staticmethod
    def goes_through(source):
        """d.items(), zip() and enumerate() give pairs, not single values."""
        f = getattr(source, "func", None)
        return not (isinstance(f, ast.Attribute) and f.attr == "items" or isinstance(f, ast.Name) and f.id in (
            "zip", "enumerate"))

    def whole_numbers(self, n, place):
        """a & b, a | b, a ^ b, a << b and a >> b"""
        op = type(n.op)
        a, b = self.arithmetic(n.left, place), self.arithmetic(n.right, place)
        for part, v in ((n.left, a), (n.right, b)):
            if type(v) is float:
                refuse(part, "Use a whole number", "Whole")
        if op in (ast.LShift, ast.RShift):
            factor = 2 ** b if type(b) is int and 0 <= b < 30 else node("power", 2, b)
            return node("multiply", a, factor) if op is ast.LShift else node("math", "floor", node(
                "divide", a, factor))
        from .reader import changes
        if self.yes_no(n.left) and self.yes_no(n.right) and not changes(b):
            return node("not", node("equal", a, b)) if op is ast.BitXor else node(WHOLE[op], *(
                bool(x) if isinstance(x, int) else x for x in (a, b)))
        return node("bits", WHOLE[op], a, b)

    def asserted(self, n, place):
        """assert x > 0, "x is too small" ends the lesson with this text."""
        test = self.truth(n.test, place)
        outside, self.before = self.before, []
        try:
            text = self.written(n.msg, place) if n.msg else ""
            ready = self.before
        finally:
            self.before = outside
        return [node("if", node("not", test), body=[*ready, node("fail", text)])]

    # Sets

    def put_in(self, name, value):
        """Steps for s.add(value). The value can be used twice."""
        there = node("contains", value, name)
        self.parts[id(there)] = there, None         # looks at the set that the line changes
        return node("if", node("not", there), body=[node("append", value, name)])

    def set_item(self, n, place):
        if self.shape(n) is not None:
            refuse(n, "Put numbers or text in the set", "SetItem")
        return self.simple(n, place)

    def through(self, name, step):
        """Run some steps for each item of a list."""
        at = self.fresh("item_number")
        return [node("set", at, 0), node("repeat", node("size", name), body=[
            node("change", at, 1), step(node("item", node("variable", at), name))])]

    def fill_set(self, name, n, place, clear=True):
        if clear and self.uses(n, name, place):
            return self.aside(name, n, place, "set")
        out = [node("delete_all", name)] if clear else []
        source = self.list_name(n, place)
        if source:
            return out + (self.copied(name, source) if clear and self.shape(n) == "set" else self.through(
                source, lambda x: self.put_in(name, x)))
        if not clear and (isinstance(n, ast.BinOp) or isinstance(n, ast.Call) and not isinstance(
                n.func, ast.Name) or self.own_call(n, "set")):
            other = self.held(n, place)     # finish the other set first
            return self.through(other, lambda x: self.put_in(name, x))
        if isinstance(n, ast.Set) or not clear and isinstance(n, (ast.List, ast.Tuple)):
            fixed = [x.value for x in n.elts if isinstance(x, ast.Constant)]
            if clear and len(fixed) == len(n.elts) == len(set(fixed)):
                return out + [node("append", self.expr(x, place), name) for x in n.elts]
            for x in n.elts:
                out += [*self.taken(lambda x=x: [self.put_in(name, self.set_item(x, place))])]
            return out
        if isinstance(n, (ast.SetComp, ast.GeneratorExp)):
            return out + self.comprehension(name, n, place, lambda within: [self.put_in(
                name, self.set_item(n.elt, within))])
        if isinstance(n, ast.BinOp):
            if type(n.op) not in SET_OPERATORS:
                refuse(n, "Join sets with | & - or ^", "ListUse", name=ast.unparse(n)[:40])
            return out + self.joined_sets(name, SET_OPERATORS[type(n.op)], n.left, [n.right], n, place)
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute) and f.attr in JOINING and not n.keywords:
                return out + self.joined_sets(name, f.attr, f.value, n.args, n, place, True)
            if isinstance(f, ast.Attribute) and f.attr == "copy" and not n.args:
                return out + self.fill_set(name, f.value, place, False)
            if isinstance(f, ast.Name) and f.id in self.functions:
                step = self.apply(n, place, False)
                return [step, *out, *self.copied(name, self.answered(n))]
            if isinstance(f, ast.Name) and f.id == "set":
                if len(n.args) > 1 or n.keywords:
                    refuse(n, "Check the inputs for set", "Inputs", name="set")
                return out + (self.members(name, n.args[0], place) if n.args else [])
        if isinstance(n, ast.Subscript) and self.shape(n.value) == "set":
            refuse(n, "A set has no order", "SetMethod", name="[ ]")
        if self.shape(n) == "list" or self.is_text(n):
            return out + self.members(name, n, place)
        refuse(n, "Write the set with { }", "SetMake", name=ast.unparse(n)[:40])

    def taken(self, make):
        """Steps together with what prepares them, so that one item follows the other."""
        ready = len(self.before or ())
        steps = make()
        prepared = (self.before or [])[ready:]
        del (self.before or [])[ready:]
        return prepared + steps

    def members(self, name, source, place):
        """Put everything that a loop can go through in a set."""
        if self.shape(source) in ("table", "matrix"):
            refuse(source, "Put numbers or text in the set", "SetItem")
        if isinstance(source, ast.Call) and isinstance(source.func, ast.Attribute) and source.func.attr == "values" and (
                self.shape(source.func.value) == "groups"):
            refuse(source, "Put numbers or text in the set", "SetItem")
        if self.list_name(source, place) or isinstance(source, (ast.List, ast.Tuple, ast.GeneratorExp, ast.Set)):
            return self.fill_set(name, source, place, False)
        item = self.fresh("item")
        loop = ast.For(ast.Name(item, ast.Store()), source, [], [])
        ast.fix_missing_locations(ast.copy_location(loop, source))
        return self.each(loop, place, [self.put_in(name, node("variable", item))])

    def a_set(self, n, place):
        """The other side of s |= t, which has to be a set."""
        if self.shape(n) != "set":
            refuse(n, "Use two sets", "SetTogether", name=ast.unparse(n)[:40])
        return n

    def as_set(self, n, place, any_list):
        """The name of a set, or of a list for s.union(numbers)."""
        shape = self.shape(n)
        if shape != "set" and not (any_list and (shape == "list" or self.list_name(n, place))):
            refuse(n, "Use two sets", "SetTogether", name=ast.unparse(n)[:40])
        return self.held(n, place)

    def joined_sets(self, name, op, first, others, n, place, any_list=False):
        """Steps for a | b, a & b, a - b and a ^ b. The set starts empty."""
        if len(others) != 1:
            refuse(n, f"Check the inputs for {op}", "Inputs", name=op)
        a, b = self.as_set(first, place, False), self.as_set(others[0], place, any_list)
        if op == "union":
            return [*self.copied(name, a), *self.through(b, lambda x: self.put_in(name, x))]

        def only(source, other, there):
            def one(x):
                test = node("contains", x, other)
                return node("if", test if there else node("not", test), body=[node("append", x, name)])
            return self.through(source, one)

        if op == "intersection":
            return only(a, b, True)
        if op == "difference":
            return only(a, b, False)
        return [*only(a, b, False), *self.through(b, lambda x: node("if", node("not", node(
            "contains", x, a)), body=[self.put_in(name, x)]))]

    def set_method(self, n, place, target=None):
        """s.add(x) and its relatives as steps."""
        name, op, args = self.list_name(n.func.value, place), n.func.attr, n.args
        if not n.keywords:
            if op == "clear" and not args:
                return [node("delete_all", name)]
            if op == "add" and len(args) == 1:
                return [self.put_in(name, self.set_item(args[0], place))]
            if op in ("remove", "discard") and len(args) == 1:
                value = self.set_item(args[0], place)
                step = node("delete", node("find", value, name), name)
                return [step if op == "remove" else node("if", node("contains", value, name), body=[step])]
            if op == "pop" and not args:
                return [*([node("set", target, node("item", 1, name))] if target else []), node("delete", 1, name)]
            if op == "update" and len(args) == 1:
                if self.uses(args[0], name, place):
                    other = self.held(ast.copy_location(ast.Call(ast.copy_location(ast.Name(
                        "set", ast.Load()), n), args, []), n), place)
                    return self.through(other, lambda x: self.put_in(name, x))
                return self.fill_set(name, args[0], place, False)
        refuse(n, f"Unsupported set method: {op}", "SetMethod", name=op)

    def set_value(self, n, place):
        """s.pop() and s.issubset(t) as values."""
        op, args = n.func.attr, n.args
        if op == "pop" and not args and self.list_name(n.func.value, place):
            name, kept = self.list_name(n.func.value, place), self.fresh("item")
            self.at_once(self.set_method(n, place, kept), n, {name})
            return node("variable", kept)
        if op in COMPARING and len(args) == 1 and not n.keywords:
            a, b = self.as_set(n.func.value, place, False), self.as_set(args[0], place, True)
            if op == "isdisjoint":
                return self.all_there(a, b, False)
            return self.all_there(a, b) if op == "issubset" else self.all_there(b, a)
        if op in ("add", "remove", "discard", "clear", "update"):
            refuse(n, f"{op} changes the set and returns no value", "NoReturn", name=op)
        refuse(n, f"Unsupported set method: {op}", "SetMethod", name=op)

    def all_there(self, a, b, there=True):
        """Is every item of one list in the other, or none of them?"""
        flag = self.fresh("missing")

        def one(x):
            test = node("contains", x, b)
            return node("if", node("not", test) if there else test, body=[node("set", flag, 1), node("break")])

        self.prepare(node("set", flag, 0), *self.through(a, one))
        return node("equal", node("variable", flag), 0)

    def compared_sets(self, op, left, right, n, place):
        """a <= b: is a part of b?"""
        if op in (ast.Is, ast.IsNot):
            refuse(n, "Compare with ==", "Absent", name="is")
        a, b = self.as_set(left, place, False), self.as_set(right, place, False)
        if op in (ast.Gt, ast.GtE):
            a, b, op = b, a, {ast.Gt: ast.Lt, ast.GtE: ast.LtE}[op]
        out = self.all_there(a, b)
        sizes = node("size", a), node("size", b)
        if op is ast.LtE:
            return out
        out = node("and", node("less" if op is ast.Lt else "equal", *sizes), out)
        return node("not", out) if op is ast.NotEq else out

    # Dictionaries of lists

    def group_name(self, n, place):
        return self.known_as(n, place, self.groups)

    def group_row(self, n, place):
        """The name of g and the key for g[key], or None."""
        if isinstance(n, ast.Subscript) and not isinstance(n.slice, ast.Slice) and self.shape(n.value) == "groups":
            name = self.group_name(n.value, place)
            if name is None:
                refuse(n, "Store the dictionary under a name first", "ListUse", name="{ }")
            return name, n.slice
        return None

    def group_at(self, name, key):
        """Where the list of a key begins and ends: the number of the key, and two more numbers."""
        keys, starts, items = self.groups[name]
        at = node("variable", self.keep(node("find", key, keys)))
        end = node("choose", node("less", at, node("size", keys)), node("item", node("plus", at, 1), starts), node(
            "plus", node("size", items), 1))
        return at, node("item", at, starts), end

    def group_size(self, n, place):
        """len(g[key])"""
        name, key = self.group_row(n, place)
        _, first, end = self.group_at(name, self.expr(key, place))
        return node("minus", end, first)

    def group_copy(self, to, name, at):
        """Steps that put the list of a key in a list of its own. at is the number of the key."""
        keys, starts, items = self.groups[name]
        place = self.fresh("item_number")
        end = node("choose", node("less", at, node("size", keys)), node("item", node("plus", at, 1), starts), node(
            "plus", node("size", items), 1))
        return [node("delete_all", to), node("set", place, node("minus", node("item", at, starts), 1)), node(
            "repeat", node("minus", node("minus", end, node("variable", place)), 1), body=[
                node("change", place, 1), node("append", node("item", node("variable", place), items), to)])]

    def moved(self, name, at, more):
        """The lists after this key begin later now, or earlier."""
        keys, starts, _ = self.groups[name]
        other = self.fresh("key_number")
        here = node("variable", other)
        return [node("set", other, at), node("repeat", node("minus", node("size", keys), at), body=[
            node("change", other, 1), node("replace", here, starts, node("plus", node("item", here, starts), more))])]

    def group_put(self, name, key, row, new=False):
        """Steps for g[key] = row, where row is the name of a list. The key can be used twice."""
        keys, starts, items = self.groups[name]
        begin = [node("append", node("plus", node("size", items), 1), starts), node("append", key, keys)]
        if new:
            return [*begin, *self.copied(items, row)]
        begin = node("if", node("not", node("contains", key, keys)), body=begin)
        if self.before is None:
            self.store_first()
        ready = len(self.before)
        at, first, end = self.group_at(name, key)
        found = self.before[ready:]
        del self.before[ready:]
        old, to, i = self.fresh("old_size"), self.fresh("item_number"), self.fresh("item_number")
        return [begin, *found, node("set", old, node("minus", end, first)), node("set", to, first), node(
            "repeat", node("variable", old), body=[node("delete", node("variable", to), items)]), node(
            "set", i, 0), node("repeat", node("size", row), body=[node("change", i, 1), node("insert", node(
                "item", node("variable", i), row), node("variable", to), items), node("change", to, 1)]),
                *self.moved(name, at, node("minus", node("size", row), node("variable", old)))]

    def fill_groups(self, name, n, place, clear=True):
        if clear and self.uses(n, name, place):
            return self.aside(name, n, place, "groups")
        lists = self.groups[name]
        out = [node("delete_all", x) for x in lists] if clear else []
        if isinstance(n, ast.Dict):
            if None in n.keys:
                refuse(n, "Use dictionary items", "Absent", name="**")
            fixed = [k.value for k in n.keys if isinstance(k, ast.Constant)]
            new = clear and len(fixed) == len(n.keys) == len(set(fixed))
            for k, v in zip(n.keys, n.values):
                out += self.taken(lambda k=k, v=v: self.group_entry(name, k, v, place, new))
            return out
        if self.group_name(n, place):
            return self.copy_steps(name, self.group_name(n, place), "groups")
        if isinstance(n, ast.DictComp):
            return out + self.comprehension(name, n, place, lambda within: self.group_entry(
                name, n.key, n.value, within))
        if getattr(n, "whole", False):
            return self.copy_steps(name, self.group_name(n.func.value, place), "groups")
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in self.functions:
                step = self.apply(n, place, False)
                return [step, *self.copy_steps(name, self.answered(n, "groups"), "groups")]
            if n.func.id == "dict" and not n.args and not n.keywords:
                return out
        refuse(n, "Copy each list", "DictCopy", name=ast.unparse(n.func.value if isinstance(
            n, ast.Call) and isinstance(n.func, ast.Attribute) else n.args[0] if isinstance(
            n, ast.Call) and n.args else n)[:40])

    def group_entry(self, name, key, value, place, new=False):
        """Steps for one key and its list."""
        shape = self.shape(value)
        if shape != "list":
            refuse(value, "Put lists or single values in the dictionary, not both", "DictValue")
        key = self.simple(key, place)
        self.own_row(value)
        keys, starts, items = self.groups[name]
        if new and isinstance(value, ast.List):
            return [node("append", node("plus", node("size", items), 1), starts), node("append", key, keys),
                    *self.fill(items, value, place, False)]
        return self.group_put(name, key, self.named(value, place), new)

    def group_method(self, n, place, target=None):
        """g.clear() and g.pop(key), or g[key].append(x) and its relatives."""
        op, args, row = n.func.attr, n.args, self.group_row(n.func.value, place)
        if row is None:
            name = self.group_name(n.func.value, place)
            if op == "clear" and not args:
                return [node("delete_all", x) for x in self.groups[name]]
            if op == "pop" and len(args) == 1 and not n.keywords and target is None:
                return self.group_forget(name, args[0], place)
            refuse(n, f"Unsupported dictionary method: {op}", "DictMethod", name=op)
        name, key = row
        if op not in ROW_METHODS:
            refuse(n, f"Unsupported list method: {op}", "ListMethod", name=op)
        key = self.simple(key, place)
        _, _, items = self.groups[name]
        if op == "append" and len(args) == 1 and not n.keywords:
            if self.shape(args[0]) is not None:
                refuse(n, "Put numbers or text in the list", "ListNested")
            value = self.simple(args[0], place)
            at, _, end = self.group_at(name, key)
            return [node("insert", value, end, items), *self.moved(name, at, 1)]
        if op == "extend" and len(args) == 1 and self.shape(args[0]) not in ("list", "set"):
            refuse(n, "Use a list", "ListUse", name="extend")
        if any(self.shape(x) is not None for x in args) and op != "extend":
            refuse(n, "Put numbers or text in the list", "ListNested")
        kept = self.fresh("list")
        self.lists.add(kept)
        at, _, _ = self.group_at(name, key)
        self.prepare(*self.group_copy(kept, name, at))
        same = ast.copy_location(ast.Name(kept, ast.Load()), n)
        call = ast.copy_location(ast.Call(ast.copy_location(ast.Attribute(same, op, ast.Load()), n), args,
                                          n.keywords), n)
        return [*self.method(call, place, target), *self.group_put(name, key, kept)]

    def group_forget(self, name, key, place):
        """del g[key]"""
        keys, starts, items = self.groups[name]
        at, first, end = self.group_at(name, self.expr(key, place))
        old, to = self.fresh("old_size"), self.fresh("item_number")
        return [node("set", old, node("minus", end, first)), node("set", to, first), node(
            "repeat", node("variable", old), body=[node("delete", node("variable", to), items)]),
            *self.moved(name, at, node("minus", 0, node("variable", old))), node("delete", at, keys), node(
                "delete", at, starts)]

    def group_store(self, target, value, place):
        """g[key] = [1, 2] or g[key][0] = 5, or None if this is something else."""
        row = self.group_row(target, place)
        if row:
            if self.shape(value) != "list":
                refuse(target, "Put lists or single values in the dictionary, not both", "DictValue")
            self.own_row(value)
            # Python works out the list first.
            source = self.named(value, place)
            return self.group_put(row[0], self.simple(row[1], place), source)
        inner = self.group_row(target.value, place)
        if inner is None:
            return None
        value = self.simple(value, place)
        at, first, end = self.group_at(inner[0], self.simple(inner[1], place))
        where = self.simple(self.item_number(target.slice, None, place, node("minus", end, first)), place)
        inside = node("and", node("greater", where, 0), node("not", node("greater", where, node("minus", end, first))))
        return [node("replace", node("choose", inside, node("plus", node("minus", first, 1), where), 0),
                     self.groups[inner[0]][2], value)]

    def group_loop(self, n, targets, name, place, read):
        """for key, row in g.items(), and for row in g.values()"""
        if len(targets) != 2 or not all(t is None or isinstance(t, ast.Name) for t in targets):
            refuse(n, "Use one name for the item", "For")
        if n is self.now and self.differs(self.key(targets[1]), self.key(n.iter.func.value) if isinstance(
                n.iter.func.value, ast.Name) else None, n, n.body):
            refuse(n, "Copy the list with list()", "RowCopy", name=targets[1].id)
        keys, at = self.groups[name][0], self.fresh("key_number")
        here, to = node("variable", at), self.register(self.name(targets[1], place), "list")
        return [node("set", at, 0), node("repeat", node("size", keys), body=[
            node("change", at, 1), *([node("set", self.single(targets[0], place), node(
                "item", here, keys))] if targets[0] else []),
            *self.group_copy(to, name, here), *read()])]
