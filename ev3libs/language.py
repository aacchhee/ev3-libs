"""Parse and validate EV3 lessons without executing Python source."""

import ast
import keyword
import math
import re
from textwrap import indent

from .operations import OPERATIONS
from .reader import VALUES, Located, Reader, event_initializers


MAX_SOURCE_CHARS = 40000
MAX_OPERATIONS = 2000

OPS = {"plus": "+", "minus": "-", "multiply": "*", "divide": "/", "mod": "%",
       "less": "<", "equal": "==", "greater": ">", "and": "and", "or": "or"}
WORDS = {"print": "print({0})", "break": "break", "continue": "continue", "leave": "return",
         "return": "return {0}", "power": "({0} ** {1})", "least": "min({0}, {1})", "most": "max({0}, {1})",
         "trunc": "int({0})", "choose": "({1} if {0} else {2})", "copies": "({0} * {1})", "total": "sum({1})", "lowest": "min({1})",
         "highest": "max({1})", "atan2": "math.degrees(math.atan2({0}, {1}))", "columns": "len({2}[{0} - 1])",
         "cell": "{3}[{0} - 1][{1} - 1]", "put": "{4}[{0} - 1][{1} - 1] = {3}", "row": "{4} = list({3}[{0} - 1])",
         "set_row": "{3}[{0} - 1] = list({4})", "add_row": "{3}.append(list({2}))", "delete_row": "{2}.pop({0} - 1)",
         "nothing": "None", "is_none": "({0} is None)", "gcd": "math.gcd({0}, {1})",
         "power_mod": "pow({0}, {1}, {2})",
         "letter": "{1}[{0} - 1]", "part": "{0}[{1} - 1:{2}]", "inside": "({0} in {1})",
         "pair": "({0}, {1})", "pair_of": "tuple({1})", "unpair": "{1}[{0} - 1]", "members": "str({2})",
         "fail": "assert False, {0}",
         "groups": "str({4})", "pairs": "dict(zip({3}, {4}))", "copy_array": "{3} = {2}.copy()", "matmul": "{5} = {3} @ {4}",
         "dot": "({2} @ {3})", "transpose": "{3} = {2}.T", "full": "{4} = np.full(({1}, {2}), {0})",
         "identity": "{2} = np.eye({0})", "solve": "{7} = np.linalg.solve({4}, {5})"}
SYMBOLS = {"plus": "+", "minus": "-", "multiply": "*", "divide": "/", "power": "**"}


def identifier(text):
    if (not isinstance(text, str) or len(text) > 40 or not text.isidentifier()
            or keyword.iskeyword(text) or text in ("robot", "range", "_")):
        raise ValueError(f"Choose a Python name instead of {text!r}")
    return text


def parameters(text):
    names = [identifier(part.strip()) for part in text.split(",")] if text.strip() else []
    if len(set(names)) != len(names):
        raise ValueError("Give each input a different name")
    return names


def validate(program):
    count, inside = 0, False

    def visit(block, kinds, depth):
        try:
            check(block, kinds, depth)
        except ValueError as error:
            # Values are plain dictionaries. The innermost statement is the useful place.
            if isinstance(block, Located) and not hasattr(error, "block"):
                error.block = block
            raise

    def check(block, kinds, depth):
        nonlocal count
        count += 1
        if count > MAX_OPERATIONS or depth > 24:
            raise ValueError(f"Use at most {MAX_OPERATIONS} steps and 24 levels")
        if not isinstance(block, dict) or block.get("op") not in OPERATIONS:
            raise ValueError("Expected a supported step")
        op = block["op"]
        spec = OPERATIONS[op]
        if spec["kind"] not in kinds:
            raise ValueError(f"{op} cannot go here")
        if op in ("return", "leave") and not inside:
            raise ValueError("Use return in a function")
        args = block.get("args", [])
        # Saved lessons omit the default front.
        sizes = (2, 3) if op == "wheels" else (len(spec["args"]),)
        if not isinstance(args, list) or len(args) not in sizes:
            raise ValueError(f"Check the inputs for {op}")
        for (key, default), value in zip(spec["args"].items(), args):
            if isinstance(default, list):
                if value not in default:
                    raise ValueError(f"{op} needs a {key} from {default}")
            elif isinstance(default, str) and default.startswith("@"):
                if key == "params":
                    parameters(value)
                else:
                    identifier(value)
            elif isinstance(value, dict):
                visit(value, VALUES, depth + 1)
            elif type(value) in (float, int, bool):
                if abs(value) > 1e9 or not math.isfinite(value):
                    raise ValueError("Choose a smaller number")
            elif not isinstance(value, str) or len(value) > 250:
                raise ValueError("Use a number, text or a reporter")
        expected = {"op", "args"}
        if spec["kind"] in ("loop", "hat", "branch"):
            expected.add("body")
        if spec["kind"] == "branch":
            expected.add("otherwise")
        if set(block) != expected:
            raise ValueError(f"Check the body of {op}")
        for field in expected & {"body", "otherwise"}:
            if not isinstance(block[field], list):
                raise ValueError("Expected a stack")
            # A chain of elif is one level, however long it is.
            chain = field == "otherwise" and len(block[field]) == 1
            for child in block[field]:
                visit(child, {"action", "loop", "branch"}, depth + (not chain))

    if not isinstance(program, list) or not program:
        raise ValueError("Add an entry point for the lesson")
    for stack in program:
        inside = isinstance(stack, dict) and stack.get("op") == "define"
        visit(stack, {"hat"}, 0)
    names = [s["args"][0] for s in program if s["op"] == "define"]
    if len(names) != len(set(names)):
        raise ValueError("Give each function a different name")
    return program


def render(b):
    if not isinstance(b, dict):
        # Give integral numbers the same spelling whether they arrive as floats or integers.
        if type(b) is float and b.is_integer():
            return str(int(b))
        return repr(b)
    op = b["op"]
    a = [render(v) for v in b["args"]]
    if op == "wheels" and b["args"][2:] == ["normal"]:
        a.pop()
    if op == "minus" and b["args"][1] == 1 and isinstance(b["args"][0], dict) and b["args"][0]["op"] == "find":
        value, items = b["args"][0]["args"]     # x.index(v) counts from 0, the step from 1
        return f"{items}.index({render(value)})"
    if op in OPS:
        return f"({a[0]} {OPS[op]} {a[1]})"
    if op == "not":
        return f"(not {a[0]})"
    if op == "variable":
        return b["args"][0]
    if op in ("set", "change"):
        return b["args"][0] + (" = " if op == "set" else " += ") + a[1]
    if op == "combine":
        operation, first, second, to = b["args"]
        return f"{to} = {first} {SYMBOLS[operation]} {second}"
    if op == "spread":
        operation, name, _, to = b["args"]
        return f"{to} = {a[2]} {'-' if operation == 'from' else '/'} {name}" if operation in ("from", "into") else (
            f"{to} = {name} {SYMBOLS[operation]} {a[2]}")
    if op == "bits":
        return f"({a[1]} {dict(zip(('and', 'or', 'xor'), '&|^'))[b['args'][0]]} {a[2]})"
    if op == "to_number":
        return f"{b['args'][1]}({a[0]})"
    if op in WORDS:
        return WORDS[op].format(*a, *(v for v in b["args"] if isinstance(v, str)))
    if op == "apply":
        return f"{b['args'][0]}({', '.join(a[1:])})"
    if op == "drive":
        turn, amount, unit, speed = b["args"]
        if (type(turn) in (int, float) and -100 <= turn <= 100 and int(turn*2) == turn*2):
            duration = a[1] if unit == "seconds" else f"{unit}={a[1]}"
            return f"robot.drive({duration}, speed={a[3]}, turn={int(-turn*2)})"
    if op == "global":
        return "global " + ", ".join(b["names"])
    if op == "decimals":
        return f"f'{{{a[0]}:{b['args'][1]}}}'"
    if op in ("find", "occurs"):
        return f"({b['args'][1]}.index({a[0]}) + 1)" if op == "find" else f"{b['args'][1]}.count({a[0]})"
    if op == "sort":
        return f"{b['args'][0]}.sort({'reverse=True' if b['args'][1] else ''})"
    if op == "contains":
        return f"({a[0]} in {b['args'][1]})"
    if op == "define":
        name, params = b["args"]
        return f"def {name}({params}):\n" + suite(b["body"])
    if op == "repeat":
        header = f"for _ in range({a[0]}):"
    elif op == "count":
        first = [] if b["args"][1] == 0 and b["args"][3] == 1 else a[1:2]
        header = f"for {b['args'][0]} in range({', '.join([*first, a[2], *([] if b['args'][3] == 1 else a[3:])])}):"
    elif op == "forever":
        header = "while True:"
    elif op == "until":
        test = b["args"][0]
        inner = test["args"][0] if isinstance(test, dict) and test["op"] == "not" else None
        # "while x" is until(not x). Another "not" or a fixed value would be read as a different step.
        header = f"while {render(inner) if isinstance(inner, dict) and inner['op'] != 'not' else 'not ' + a[0]}:"
    elif op in ("if", "if_else"):
        header = f"if {a[0]}:"
    else:
        call = f"robot.{op}({', '.join(a)})"
        if OPERATIONS[op]["kind"] != "hat":
            return call
        header = f"with {call}:"
    text = header + "\n" + suite(b["body"])
    if "otherwise" in b:
        text += "\nelse:\n" + suite(b["otherwise"])
    return text


def tidy(text):
    """Leave out brackets around a whole value: if (a > b): and x = (a + b)."""
    out = []
    for line in text.split("\n"):
        found = re.fullmatch(r"(\s*(?:(?:el)?if |while |return |[^\W\d]\w* \+?= ))\((.*)\)(:?)", line)
        if found:
            try:
                if ast.dump(ast.parse(f"({found[2]})")) == ast.dump(ast.parse(found[2])):
                    line = found[1] + found[2] + found[3]
            except SyntaxError:
                pass        # the first and the last bracket are not a pair
        out.append(line)
    return "\n".join(out)


def suite(body):
    return indent("\n".join(map(render, body)) or "pass", "    ")


def every(blocks):
    """Every step and value."""
    for b in blocks:
        yield b
        yield from every([v for v in b["args"] if isinstance(v, dict)])
        for field in ("body", "otherwise"):
            yield from every(b.get(field, ()))


class SourceProgram(list):
    """Keep Python source with the parsed program."""
    def __init__(self, stacks, source, shared=None):
        super().__init__(stacks)
        self.source = source
        self.shared = shared


def from_python(source, *, wrapper_module=None):
    reader = _reader(source, None, wrapper_module)
    # Exclude function locals and temporary names introduced by lowering Python.
    shared = frozenset(k for k in reader.assigned if isinstance(k, str))
    return SourceProgram(validate(reader.stacks()), source, shared)


def stacks_of(source, issues=None, *, wrapper_module=None):
    """Read the stacks without checking their values. With a list of issues, note refusals and go on."""
    return _reader(source, issues, wrapper_module).stacks()


def _reader(source, issues, wrapper_module):
    if len(source) > MAX_SOURCE_CHARS:
        raise ValueError("The lesson accepts up to 40,000 characters")
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        raise ValueError(f"Line {error.lineno} · {error.msg}") from None
    return Reader(tree, issues, wrapper_module=wrapper_module)
