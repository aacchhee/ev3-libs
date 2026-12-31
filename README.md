# EV3 Python library

[**GPL-3.0-or-later**](NOTICE) · [Full licence text](LICENSE)

Compile Python lessons to `.rbf` programs for stock LEGO MINDSTORMS EV3
firmware. Simulate a lesson offline, save it to start from the brick menu,
or use the same program bytes over a verified connection.

The compiler and library are made by **Andrey Chesnokov**.

The library uses [ev3_dc 0.9.10.2](https://github.com/ChristophGaukel/ev3-python3)
by **Christoph Gaukel** for EV3 command encoding, communication and file
transfer. It is installed automatically. See its [copyright and GPL-3.0-or-later
notice](ev3-dc-notice.txt).

From the root of this checkout, install the matching library with

```sh
python -m pip install .
```

In a lesson, name the left and right motors as you face the front of the robot.
Use `robot.wheels("B", "C")` when positive motor speed drives it forward.
Use `robot.wheels("B", "C", "turned")` when negative motor speed drives it
forward. This sets the direction for Movement, including steering and tank
driving. Individual motor commands and readings always use the motor's own
direction. A drive that is already running keeps its wheels and front.

The first Start stack assigns its leading constants and fills literal lists
before the first event check. This lets a timer event use a value such as
the initial tempo. A calculation, wait or other instruction ends this
initialization. The remaining steps run alongside the event handlers.

Python 3.10 or newer is required. The library installs its pinned hardware driver.

```python
from ev3libs import Lesson

lesson = Lesson.from_python("""
for _ in range(3):
    robot.beep(523, 0.15)
    robot.wait(0.1)
""")
print(lesson.simulate())
lesson.save("Lesson.rbf")
```

Lessons can use tables such as `[[1, 2], [3, 4]]`, dictionaries, sets, also with pairs such as
`(x, y)`, sorting with `key=`, `deque`, `None`, `math.atan2` and a small part of numpy.

```python
lesson = Lesson.from_python("""
import numpy as np

A = np.array([[2.0, 1.0], [1.0, 3.0]])
b = np.array([3.0, 5.0])
x = np.linalg.solve(A, b)
robot.write(round(x[0], 2), 1)
""")
```

The EV3 has no numpy of its own. The compiler writes the steps for it, see
[what works](DESIGN.md#tables-dictionaries-and-arrays).

`Lesson.from_python` parses the supported Python subset without executing
the source. Use `from robot import Robot, brick_lesson` for the lower-level
robot API and checked methods. See [the compiler design](DESIGN.md),
[the motor API](AXES.md) and [sensor commands](SENSORS.md).

From a source checkout, `python lesson.py` saves the chime and
`python rehearse.py` traces the sample lessons without hardware. Run
`python -m inspect_brick` to view connected devices. In the checkout,
`python -m upload` and `python -m run_demo` transfer and run reference programs. See [bench procedures](BENCH.md) for hardware checks.

[EV3 Models](https://github.com/aacchhee/ev3-models) contains the model-specific
programs and building guides. [Brick Studio](https://aacchhee.github.io/brickstudio/)
provides the editor and guide reader.

## Transfer from Windows

On the computer beside the EV3, create a virtual environment and install
the library from the checkout.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
```

Pair the EV3 in Windows. Disable iPhone/iPad mode on the brick and close
EV3 Classroom to release its connection. Find the 12 hexadecimal digits
under **Settings → Brick Info → ID** on the EV3.

```powershell
$id = Read-Host "EV3 brick ID"
.\.venv\Scripts\python.exe -m inspect_brick $id
.\.venv\Scripts\python.exe -m lesson --upload $id
```

The upload command writes and verifies `PyRBF/Lesson.rbf`. Start it from
**File Navigation → PyRBF → Lesson** on the brick. Use another filename
for any lesson you want to keep.

## Development

```sh
python -m pip install .
python build.py
python lesson.py
python rehearse.py
git diff --exit-code -- programs/
python -m unittest discover -s tests
python -O -m unittest discover -s tests
```

The reference fixtures have the assembly
source in [tests/reference](tests/reference).

## Checking classroom hardware

`image, required = lesson.robot().compile_with_ports()` builds a lesson
offline and collects the sockets checked by its instructions. With a
connected brick, call `read_ports(brick)` from `ev3libs.transport` to read
all eight device types without changing modes or moving a motor. Check
`required.mismatch(snapshot)` before starting. A match returns None.
Treat missing or malformed replies as a failed check. Keep the EV3's own
run-time checks because a cable can move after a successful scan.

## Live measurements

[Record on the brick and retrieve CSV](CAPTURE.md) with a separate sampler, typed buffers and read-only Bluetooth retrieval. Two recordings worked on a real EV3. Timing and most modes are not checked there yet.
