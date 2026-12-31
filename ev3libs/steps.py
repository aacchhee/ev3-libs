"""The small pieces that reader.py and tables.py share."""

import ast


class Refusal(ValueError):
    """A line that the EV3 cannot run. The code identifies the reason."""

    def __init__(self, line, message, code, **params):
        super().__init__(f"Line {line} · {message}")
        self.line, self.code, self.params = line, code, params


def refuse(n, message, code="Statement", **params):
    raise Refusal(n.lineno, message, code, **params)


def node(op, *args, body=None, otherwise=None):
    b = {"op": op, "args": list(args)}
    if body is not None:
        b["body"] = body
    if otherwise is not None:
        b["otherwise"] = otherwise
    return b


def returns(fn):
    """The return statements of this function."""
    for n in ast.walk(fn):
        if isinstance(n, ast.Return):
            yield n


def attribute(n, *names):
    """x.keys() → "keys", if it is one of these names."""
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in names:
        return n.func.attr
    return None
