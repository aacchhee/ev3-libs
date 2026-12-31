"""Read pairs in sets and as keys, and sort by a rule, for reader.Reader.

    pos = (x, y)            a list of two items, as before
    visited.add((x, y))     a set keeps the pair as one value, see words.pair
    dist[(x, y)] = 5        so does a dictionary with its keys

A set or a dictionary keeps either pairs or single values. Taking a pair out gives a list again.
"""

import ast

from .steps import attribute, node, refuse

KEYED = ("dict", "groups")


def looked_at(n):
    """What sorted(numbers, key=…) and min(numbers, key=…) go through."""
    return n.args[0].generators[0].iter


class Pairs:
    # Which sets and dictionaries hold pairs

    def by_key(self, n):
        """d[key], also with a pair as in d[x, y]"""
        return isinstance(n, ast.Subscript) and not isinstance(n.slice, ast.Slice) and self.shape(n.value) in KEYED

    def is_pair(self, n):
        return n is not None and self.shape(n) == "list"

    def holds_pairs(self, n):
        """Does this set or dictionary certainly hold pairs?"""
        if isinstance(n, ast.Name):
            return self.key(n) in self.paired_names
        if isinstance(n, ast.Set):
            return any(map(self.is_pair, n.elts))
        if isinstance(n, ast.SetComp):
            return self.is_pair(n.elt)
        if isinstance(n, ast.Dict):
            return any(map(self.is_pair, n.keys))
        if isinstance(n, ast.DictComp):
            return self.is_pair(n.key)
        if isinstance(n, ast.BinOp):
            return self.holds_pairs(n.left) or self.holds_pairs(n.right)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            if n.func.attr in ("copy", "keys"):
                return self.holds_pairs(n.func.value)
            return self.shape(n.func.value) == "set" and any(map(self.gives_pairs, (n.func.value, *n.args)))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
            if n.func.id in self.functions:
                return n.func.id in self.pairing
            if n.func.id == "set":
                return any(map(self.gives_pairs, n.args))
            return n.func.id == "dict" and any(map(self.holds_pairs, n.args))
        return False

    def gives_pairs(self, n):
        """Does a loop over this get a list each time?"""
        return self.shape(n) == "table" or self.shape(n) in ("set", *KEYED) and self.holds_pairs(n)

    def note_pairs(self, n):
        """Learn from one part of the lesson that a name holds pairs."""
        def note(name, sure):
            if sure and isinstance(name, ast.Name):
                self.paired_names.add(self.key(name))

        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                both = zip(t.elts, n.value.elts) if isinstance(t, (ast.Tuple, ast.List)) and isinstance(
                    n.value, (ast.Tuple, ast.List)) else [(t, n.value)]
                for name, v in both:
                    note(name, self.shape(v) in ("set", *KEYED) and self.holds_pairs(v))
        elif isinstance(n, ast.AugAssign) and self.shape(n.target) == "set":
            note(n.target, self.gives_pairs(n.value))
        elif self.by_key(n):
            note(n.value, self.is_pair(n.slice))
        elif isinstance(n, ast.Compare):
            for op, a, b in zip(n.ops, [n.left, *n.comparators], n.comparators):
                if isinstance(op, (ast.In, ast.NotIn)) and self.shape(b) in ("set", *KEYED):
                    note(b, self.is_pair(a))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.args:
            shape, first = self.shape(n.func.value), n.args[0]
            if shape == "set" and n.func.attr in ("add", "remove", "discard") or shape in KEYED and n.func.attr in (
                    "get", "pop", "setdefault"):
                note(n.func.value, self.is_pair(first))
            elif shape in ("set", *KEYED) and n.func.attr == "update":
                note(n.func.value, self.gives_pairs(first))
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in self.functions:
            fn = self.functions[n.func.id]
            for name, v in [*zip([a.arg for a in fn.args.args], n.args), *((k.arg, k.value) for k in n.keywords)]:
                if self.shape(v) in ("set", *KEYED):
                    if self.holds_pairs(v):
                        self.paired_names.add((fn.name, name))
                    note(v, (fn.name, name) in self.paired_names)       # visit(seen) puts the first pair in seen

    # Pairs as values

    def codes(self, n, place):
        """The list on the EV3 with the pairs of this set or dictionary, or None if it holds single values."""
        source = n.func.value if isinstance(n, ast.Call) and isinstance(
            n.func, ast.Attribute) and n.func.attr == "keys" and not n.args else n
        shape = self.shape(source)
        if shape not in ("set", *KEYED):
            return None
        name = self.any_name(source, place)
        if name is None:
            if not self.holds_pairs(source):
                return None
            name = self.held(source, place)
        name = self.keys_of(name)
        return name if name in self.pair_lists else None

    def keys_of(self, name):
        return (self.dicts.get(name) or self.groups.get(name) or (name,))[0]

    def all_different(self, items):
        """Are these fixed values or pairs of them, each only once?"""
        fixed = [tuple(x.value for x in n.elts) if isinstance(n, ast.Tuple) else n.value for n in items if isinstance(
            n, ast.Constant) or isinstance(n, ast.Tuple) and all(isinstance(x, ast.Constant) for x in n.elts)]
        return len(fixed) == len(items) == len(set(fixed))

    def as_key(self, n, name, place):
        """The value that stands for an item of a set, or for a key of a dictionary."""
        if not isinstance(n, ast.AST):
            return n
        shape = self.shape(n)
        if self.keys_of(name) not in self.pair_lists:
            if shape is not None:
                refuse(n, "Put numbers or text in the set", "SetItem")
            return self.expr(n, place)
        if shape != "list":
            refuse(n, "Keep pairs and single values apart", "PairMixed", name=ast.unparse(n)[:40])
        return self.as_pair(n, place)

    def as_pair(self, n, place):
        if isinstance(n, ast.Tuple):
            if len(n.elts) != 2 or any(self.shape(x) is not None for x in n.elts):
                refuse(n, "Use two numbers or two texts in a pair", "PairItems")
            if self.is_text(n.elts[0]) and self.plain_number(n.elts[1]) or self.is_text(
                    n.elts[1]) and self.plain_number(n.elts[0]):
                refuse(n, "Use two numbers or two texts in a pair", "PairItems")
            return node("pair", *(self.expr(x, place) for x in n.elts))
        made = [n] if not isinstance(n, ast.Name) else [getattr(x, "value", None) for x in self.assigned.get(
            self.key(n), [None])]
        if all(isinstance(x, (ast.List, ast.ListComp)) for x in made):
            refuse(n, "Write a pair with ( )", "PairList", name=ast.unparse(n)[:40])
        return node("pair_of", self.named(n, place))

    def plain_number(self, n):
        return self.plain(n) and not self.is_text(n)

    def take_pair(self, target, code, place):
        """Steps that give a pair to one name as a list, or to two names."""
        if isinstance(target, ast.Name):
            name = self.register(self.name(target, place), "list")
            return self.pair_list(name, code)
        if not isinstance(target, ast.Tuple) or len(target.elts) != 2 or not all(
                isinstance(t, ast.Name) for t in target.elts):
            refuse(target, "Use one name for the item", "For")
        return [node("set", self.single(t, place), node("unpair", i, code)) for i, t in enumerate(target.elts, 1)]

    def take_key(self, target, value, keys, place):
        """Steps for the key in a loop over d.items()"""
        return self.take_pair(target, value, place) if keys in self.pair_lists else [
            node("set", self.single(target, place), value)]

    @staticmethod
    def pair_list(name, code, clear=True):
        """Steps that put the two values of a pair in a list."""
        return [*([node("delete_all", name)] if clear else []), *(
            node("append", node("unpair", i, code), name) for i in (1, 2))]

    def each_pair(self, n, target, codes, number, start, backwards, place, read):
        """for x, y in visited"""
        at = self.fresh("pair_number")
        here = node("variable", at)
        step = [node("change", at, -1 if backwards else 1), *self.take_pair(target, node("item", here, codes), place)]
        if number is not None:
            step.append(node("set", self.single(number, place), node("plus", node("minus", here, 1), start)))
        return [node("set", at, node("plus", node("size", codes), 1) if backwards else 0),
                node("repeat", node("size", codes), body=step + read())]

    def rows_of_pairs(self, name, codes):
        """Steps that put every pair in a table as a row."""
        row = self.fresh("row")
        self.lists.add(row)
        return self.through(codes, lambda x: [*self.pair_list(row, x), node("add_row", row, name)])

    def sorted_entries(self, n, target, source, number, start, backwards, place, read):
        """for name, score in sorted(scores.items(), key=…)"""
        call, owner = source.entries
        order, _ = self.ranked(call, place)
        at = self.fresh("item_number")
        here, one, two = node("variable", at), *target.elts
        key = node("item", here, order)
        steps = self.take_pair(one, key, place) if self.is_codes(owner) else [node("set", self.single(one, place), key)]
        if self.shape(owner) == "groups":
            name = self.group_name(owner, place)
            to = self.register(self.name(two, place), "list")
            steps += self.taken(lambda: self.group_copy(to, name, self.group_at(name, key)[0]))
        else:
            name, values = self.dict_name(owner, place), self.fresh("values")
            self.lists.add(values)
            self.prepare(node("delete_all", values), *self.through(order, lambda x: [
                node("append", self.look(name, x), values)]))
            steps.append(node("set", self.single(two, place), node("item", here, values)))
        if number is not None:
            steps.append(node("set", self.single(number, place), node("plus", node("minus", here, 1), start)))
        return [node("set", at, node("plus", node("size", order), 1) if backwards else 0), node(
            "repeat", node("size", order), body=[node("change", at, -1 if backwards else 1), *steps, *read()])]

    # Lists that are compared

    def same_lists(self, a, b, place):
        """a == b for two lists, as a value. Steps before it do the work where that is needed."""
        parts = [None if self.list_name(x, place) else x.elts if isinstance(x, (ast.List, ast.Tuple)) else None
                 for x in (a, b)]
        if None not in parts:
            return len(parts[0]) == len(parts[1]) and self.all_of([node("equal", *(
                self.once(self.expr(x, place), "value") for x in both)) for both in zip(*parts)])
        if parts[0] is not None:
            a, b, parts = b, a, parts[::-1]
        first = self.named(a, place)
        if parts[1] is not None:
            if any(self.shape(x) is not None for x in parts[1]):
                refuse(b, "Put numbers or text in the list", "ListNested")
            return self.all_of([node("equal", node("size", first), len(parts[1])), *(
                node("equal", node("item", i, first), self.once(self.expr(x, place), "value")) for i, x in enumerate(parts[1], 1))])
        second, flag, at = self.named(b, place), self.fresh("different"), self.fresh("item_number")
        here = node("variable", at)
        self.prepare(node("set", flag, 0), node("set", at, 0), node(
            "if_else", node("equal", node("size", first), node("size", second)), body=[
                node("repeat", node("size", first), body=[node("change", at, 1), node("if", node("not", node(
                    "equal", node("item", here, first), node("item", here, second))), body=[
                        node("set", flag, 1), node("break")])])],
            otherwise=[node("set", flag, 1)]))
        return node("equal", node("variable", flag), 0)

    @staticmethod
    def all_of(tests):
        out = tests[0] if tests else True
        for t in tests[1:]:
            out = node("and", out, t)
        return out

    def row_in(self, row, table, place):
        """(x, y) in points, where points is a list of pairs"""
        return node("equal", self.row_found(row, table, place)[0], 1)

    def row_found(self, row, table, place):
        """Steps that look for a row. Gives a value that is 1 if it is there, and its number."""
        name, flag, at = self.held(table, place), self.fresh("found"), self.fresh("row_number")
        here = node("variable", at)
        if isinstance(row, (ast.Tuple, ast.List)) and not any(self.shape(x) is not None for x in row.elts):
            values = [self.simple(x, place) for x in row.elts]
            count, item = len(values), values.__getitem__
            same = self.all_of([node("equal", node("columns", here, name), count), *(
                node("equal", node("cell", here, i + 1, name), item(i)) for i in range(count))])
            look = [node("if", same, body=[node("set", flag, 1), node("break")])]
        else:
            source, column, other = self.named(row, place), self.fresh("item_number"), self.fresh("different")
            j = node("variable", column)
            look = [node("set", column, 0), node("set", other, node("choose", node("equal", node(
                "columns", here, name), node("size", source)), 0, 1)), node("if", node("equal", node(
                    "variable", other), 0), body=[node("repeat", node("size", source), body=[
                        node("change", column, 1), node("if", node("not", node("equal", node(
                            "cell", here, j, name), node("item", j, source))), body=[
                                node("set", other, 1), node("break")])])]),
                node("if", node("equal", node("variable", other), 0), body=[node("set", flag, 1), node("break")])]
        self.prepare(node("set", flag, 0), node("set", at, 0), node("repeat", node("size", name), body=[
            node("change", at, 1), *look]))
        return node("variable", flag), here

    # Sorting by a rule

    def key_value(self, n, first, within):
        """The number that decides about the order."""
        if self.shape(first.elt) is not None:
            refuse(n, "Sort by one number", "SortKey")
        if self.is_text(first.elt):
            refuse(n, "Only numbers can be sorted", "SortText")
        return self.simple(first.elt, within)

    def item_kept(self, first, within):
        """What a list notes for the item of this round: the item, or the pair as one value. None for a row."""
        target, source = first.generators[0].target, first.generators[0].iter
        if not isinstance(target, ast.Name):
            return None
        name = self.name(target, within)
        if self.shape(source) == "table" and not self.is_codes(source):
            return None
        return node("pair_of", name) if self.is_codes(source) else node("variable", name)

    def is_codes(self, source):
        return self.shape(source) in ("set", *KEYED) and self.holds_pairs(source) or isinstance(
            source, ast.Call) and isinstance(source.func, ast.Attribute) and source.func.attr == "keys" and (
            self.holds_pairs(source.func.value))

    def ranked(self, n, place):
        """The items in their new order, after steps that sort them: a list, and the rows if it holds row numbers.

        Every item goes before those with a larger key, from the end, so that equal ones keep their order."""
        self.sortable(n)
        first, down = n.args[0], self.descending(n)
        source = first.generators[0].iter
        keys, order = self.fresh("sort_keys"), self.fresh("sorted_items")
        self.lists.update((keys, order))
        at, rows, count = self.fresh("item_number"), None, self.fresh("row_number")
        here, start = node("variable", at), []
        if self.shape(source) == "table" and not self.is_codes(source):
            rows = self.register(self.fresh("rows"), "table")
            start = [node("delete_all", rows), node("set", count, 0)]

        def one(within):
            steps = []
            if rows:
                steps = [node("add_row", self.name(first.generators[0].target, within), rows), node(
                    "change", count, 1)]
                kept = node("variable", count)
            else:
                kept = self.item_kept(first, within)
            ready = len(self.before)
            key = self.key_value(n, first, within)
            prepared = self.before[ready:]
            del self.before[ready:]
            return [*steps, *prepared, node("set", at, node("size", keys)), node("repeat", node("size", keys), body=[
                node("if", node("not", node("greater" if down else "less", key, node("item", here, keys))),
                     body=[node("break")]), node("change", at, -1)]),
                node("insert", key, node("plus", here, 1), keys), node("insert", kept, node("plus", here, 1), order)]

        self.prepare(node("delete_all", keys), node("delete_all", order), *start,
                     *self.comprehension(None, first, place, one))
        return order, rows

    def fill_ranked(self, name, n, place, clear=True):
        """Steps for name = sorted(…, key=…) and name.sort(key=…)"""
        source = looked_at(n)
        order, rows = self.ranked(n, place)
        out = [node("delete_all", name)] if clear else []
        if rows is None:
            return out + (self.rows_of_pairs(name, order) if self.is_codes(source) else self.copied(name, order))
        row = self.fresh("row")
        self.lists.add(row)
        return out + self.through(order, lambda at: [node("row", at, rows, row), node("add_row", row, name)])

    def sortable(self, n):
        """Refuse rows of arrays, and zip() or enumerate(), which give several values at once."""
        source = looked_at(n)
        if self.shape(source) == "matrix" or attribute(source, "items") or isinstance(source, ast.Call) and isinstance(
                source.func, ast.Name) and source.func.id in ("zip", "enumerate"):
            refuse(n, "Go through a list", "KeyRow", name=getattr(n.func, "id", "sort"))

    def best(self, n, place):
        """min(names, key=…): a list with the first item that has the smallest key. A pair or a row is the list itself."""
        self.sortable(n)
        first, op = n.args[0], n.func.id
        found, lowest = self.fresh("best"), self.fresh("best_key")
        self.lists.add(found)

        def one(within):
            key, kept = self.key_value(n, first, within), self.item_kept(first, within)
            better = node("or", node("equal", node("size", found), 0), node(
                "less" if op == "min" else "greater", key, node("variable", lowest)))
            name = self.name(first.generators[0].target, within)
            keep = self.copied(found, name) if self.gives_pairs(looked_at(n)) else [node("append", kept, found)]
            return [node("if", better, body=[node("set", lowest, key), node("delete_all", found), *keep])]

        self.prepare(node("delete_all", found), *self.comprehension(None, first, place, one))
        return found
