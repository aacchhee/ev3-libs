"""Stage the pinned Python runtime for applications with embedded interpreters."""

from importlib.metadata import distribution
from pathlib import Path
from shutil import copyfile

RUNTIME_MODULES = (
    "robot", "rbf", "vm_trace", "logic", "loop_timing", "methods", "panel", "runtime",
    "recording", "runner", "sensors", "transfer", "outcomes", "motion",
)
RUNTIME_PACKAGE = (
    "__init__", "compiler", "language", "operations", "reader", "rewrite", "tables", "sets", "pairs", "steps", "native",
    "arrays", "words", "machine", "loops", "wording", "transport", "capture",
)
DRIVER = "ev3_dc==0.9.10.2"


def stage_runtime(folder, expected_version):
    package = distribution("ev3-libs")
    if package.version != expected_version:
        raise ValueError(f"Expected ev3-libs {expected_version}, found {package.version}")
    nested = folder / "ev3libs"
    nested.mkdir(parents=True, exist_ok=True)
    for base, modules in ((folder, RUNTIME_MODULES), (nested, RUNTIME_PACKAGE)):
        for name in modules:
            target = base / f"{name}.py"
            source = package.locate_file(f"ev3libs/{target.name}" if base == nested else target.name)
            copyfile(source, target)
    (folder.parent / "runtime-requirements.txt").write_text(DRIVER + "\n", encoding="utf-8")


def stage_web_backend(output):
    """Write the filesystem and encoding portions of the driver to a zip archive."""
    package = distribution("ev3_dc")
    if f"ev3_dc=={package.version}" != DRIVER:
        raise ValueError("Check the EV3 transport before changing the driver version")
    output.writestr("ev3_dc/__init__.py",
                    "from .constants import *\nfrom .functions import LCX, LCS, LVX, GVX, port_motor_input\n"
                    "from .ev3 import EV3\nfrom .file import FileSystem\n")
    for name in ("constants", "exceptions", "functions", "ev3", "file"):
        relative = f"ev3_dc/{name}.py"
        code = package.locate_file(relative).read_text(encoding="utf-8")
        if name == "ev3":
            if code.count("    import usb.util") != 1:
                raise ValueError("Unexpected USB import")
            code = code.replace("    import usb.util", "    usb = None  # Web build, no USB")
        output.writestr(relative, code)
    license_text = package.read_text("LICENSE")
    notice = (f"ev3_dc {package.version}, Christoph Gaukel. GPL-3.0-or-later.\n"
              "The web build uses a reduced __init__.py and omits USB loading in ev3.py.\n")
    output.writestr("ev3_dc/LICENSE", license_text)
    output.writestr("ev3_dc/NOTICE", notice)
    return notice + "\n" + license_text


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    stage_runtime(args.folder, args.version)
