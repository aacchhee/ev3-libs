import ast
import unittest
from pathlib import Path

from ev3libs.build_resources import RUNTIME_MODULES, RUNTIME_PACKAGE

ROOT = Path(__file__).resolve().parent.parent


class Runtime(unittest.TestCase):
    def test_staged_modules_bring_everything_they_import(self):
        staged = set(RUNTIME_MODULES) | {f"ev3libs.{name}" for name in RUNTIME_PACKAGE}
        for module in sorted(staged):
            source = (ROOT / (module.replace(".", "/") + ".py")).read_text("utf-8")
            needed = set()
            for n in ast.walk(ast.parse(source)):
                if isinstance(n, ast.Import):
                    needed |= {a.name for a in n.names}
                elif isinstance(n, ast.ImportFrom) and n.level:
                    needed |= {f"ev3libs.{n.module}"} if n.module else {f"ev3libs.{a.name}" for a in n.names}
                elif isinstance(n, ast.ImportFrom):
                    needed.add(n.module)
            ours = {name for name in needed if (ROOT / (name.replace(".", "/") + ".py")).exists()}
            self.assertLessEqual(ours, staged, module)


if __name__ == "__main__":
    unittest.main()
