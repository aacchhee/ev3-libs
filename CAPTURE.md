# Recording on a stock EV3

Recording is optional. Studio calls the same library for block and Python lessons.
An ordinary lesson keeps its existing compilation path. Selecting a recording
uses the multithreaded compiler and a dedicated sampler. Two recordings were
made and downloaded on a real EV3 so far, see [Bench checks](#bench-checks).
The other modes and the timing still need them before classroom use.

## A passive measurement

Connect a colour sensor and a motor. The motor can be turned by hand.
The code below starts no motor. Supply an open EV3 filesystem connection as
`brick`. A fresh Capture creates a new filename for each run.

```python
from ev3libs import Lesson
from ev3libs.capture import Capture, runs, download_csv
from ev3libs.transport import read_ports

light_port, wheel = "3", "B"
plan = Capture({light_port: "reflection", wheel: "both"}, period_ms=50, seconds=60)
lesson = Lesson.from_python("robot.wait(60)")
robot = lesson.robot(capture=plan)
image, required = robot.compile_with_ports()
problem = required.mismatch(read_ports(brick))
if problem:
    raise ValueError(problem)
still_running = robot.run_live(brick)
print(plan.name, still_running)
```

After the EV3 finishes, select a completed run by name. This step works
after reconnecting. It neither starts a lesson nor deletes the brick copy.

```python
from pathlib import Path

print(runs(brick))
text = download_csv(brick, plan.name)
with Path(plan.name).open("x", encoding="ascii", newline="") as out:
    out.write(text)
```

## What the CSV measures

The first row is a baseline before the student stacks start. The first
column is actual elapsed milliseconds at the end of each sequential scan.
The sample interval is a request. Missed deadlines skip ticks. Check gaps
and repeated values before estimating velocities. A timestamp is not a
motor power-on marker. A lesson ending early shortens the recording.
Reaching the selected recording limit stops the lesson too.

Select at most one mode per socket. Recording a sensor in a different
mode from the lesson is refused. Input modes are reflection, ambient,
color, rgb (three raw columns), touch (0 or 1), distance (mm), angle
(gyro degrees), gyro_rate (degrees/s), proximity (relative IR) and temperature.
The NXT temperature sensor gives degrees Celsius with two decimals, such as
21.06. All other sensor columns hold whole numbers. NXT and EV3 sensors share
reflection, ambient, touch and distance. An NXT distance changes in steps of
10 mm and is new about every 0.3 s, a temperature too, so a shorter period
repeats values.
A 2550 mm echo can mean no target. Outputs support degrees, speed or
both. Counts are the physical encoder readings before software zero offsets.
Speed is the firmware's reported percentage. Neither measures ground speed,
torque or slip. Subtract the baseline when calculating displacement.

## Capacity and file integrity

The stock [bytecode table](https://github.com/mindboards/ev3sources/blob/78ebaf5b6f8fe31cc17aa5dce0f8e4916a4fc072/lms2012/lms2012/source/bytecodes.c)
uses a signed 8-bit index for WRITE32 and a signed 32-bit index for
ARRAY_WRITE. This recorder uses typed arrays with 32-bit indices and row
counts. Sensor values and reported speeds take two bytes each. Elapsed
milliseconds and encoder angles take four. One colour sensor in reflection
mode therefore uses six bytes per row in RAM. A ten-minute run at 50 ms
has room for 12,000 rows and needs 72,000 bytes of sample memory.

The guard budgets the RAM buffer plus worst-case decimal CSV and reserves
512 KiB including the stock system reserve. It checks against the smaller
of the reported free space and the stock [6,000 KiB user budget](https://github.com/mindboards/ev3sources/blob/78ebaf5b6f8fe31cc17aa5dce0f8e4916a4fc072/lms2012/lms2012/source/lms2012.h#L257-L263).
This is conservative. It is not a guarantee of available heap or write speed.
Requests allow 10–60,000 ms periods. The elapsed-time ceiling of 2,000,000,000 ms
leaves signed arithmetic headroom. The space check normally limits duration first.

The EV3 opens a new UTC-named CSV under PyRBF before sampling. A reused
file name is refused even if started from the brick menu. The supervisor
stops the motors before writing the buffered rows and closing the CSV.
A separate .ok file contains the expected byte and row counts. Back,
power loss and faults can leave an incomplete file. Retrieval checks the
completion record, chunk lengths, EOF, columns, numeric rows and increasing
timestamps. Keep the matching files together. Existing Samples.bin logs
still use the legacy reader and its original limits.

## Bench checks

Done on a real EV3:

- 31 December 2026: three NXT temperature sensors on inputs 1 to 3. The CSV
  was downloaded, and the column of the sensor held in a hand rises.
- 28 December 2026: the infrared sensor of BOBB3E, from the Android preview.
  The CSV showed the changing reading.

Neither checked the timestamps or compared the bytes. Everything below is open.

First try a stationary sensor, then a moving target and a hand-turned wheel.
Check raw timestamps against an independent clock and compare retrieved CSV
bytes with the brick file. Test full storage, Back, unplugging a sensor and
disconnecting Bluetooth after launch. Test motion only with wheels raised,
a bounded motor command and an independent stop plan. Measure motor cut-off
and late samples with all channels selected before testing on the floor.

## Recording lesson variables

Use `recordable(lesson.program)` from `ev3libs.capture` to see the shared
numbers and flags and their CSV headings. For example, with the lesson
`gain = 0.125` followed by `robot.wait(2)`, pass
`Capture({"C": "degrees"}, variables=["gain"])` to `lesson.robot`.
The heading is `elapsed_ms,C_deg,v_gain`. The baseline ends with a comma.
A blank means no assignment yet. Zero and false both write 0, true writes 1.

Choose up to eight distinct ASCII lesson identifiers (40 characters each).
Function arguments, Python locals, text and lists are unavailable. Each
state column costs four bytes per sample and up to 16 bytes per CSV row.
Values use the EV3's single precision with nine significant decimal digits
for round trips. The scan copies state with the time after reading the ports.
Keep the original period and channel choices when comparing recordings.

## Marking events

Pass `events=True` to Capture, with or without variables. Use positive whole
codes 1–16,777,215, all exactly representable in a lesson number. Keep a
legend with the experiment. A marker records when software reaches the
operation. Use a sensor to find out when the mechanism actually moves.

```python
lesson = Lesson.from_python("""
position = 0.25
robot.mark(7)
robot.reset_timer()
robot.mark(7)
robot.wait(0.12)
position += 0.5
robot.mark(9)
""")
plan = Capture({"B": "degrees"}, period_ms=50, seconds=2,
               variables=["position"], events=True)
image = lesson.robot(capture=plan).compile()
```

The simulator shows markers in its ordinary output trace (first 500 effects).
On a normal EV3 run the code is evaluated and checked without recording.
With markers selected, the CSV starts with `elapsed_ms,event,event_seq`.
Samples have two zeros. Events have a code, a sequence starting at one,
empty physical readings and their own state. At equal milliseconds the sample
comes first, then markers in sequence. The timestamps use the recording
origin throughout timer resets. Completion counts include both kinds of row.

Up to 1024 events fit, each using eight bytes plus four per selected variable.
An extra marker stops the lesson with an incomplete recording. The recorder
reserves all event rows even if none occur. The longest possible row buffer
is sized from the wider of a sample and an event, including separators and
a terminator. Extended recordings allow 256 KiB of the reserve for two
copies of the program, thread storage and lesson lists. The rest covers
system and allocation overhead. The stock VM runs the bounded marker append
without yielding after SLEEP and publishes the count last. The supervisor
merges both buffers after stopping motors.

**Bench protocol.** On stock firmware, check free space before and after a
short stationary run. Compare two back-to-back marks, a timer reset and a
final mark with the saved sequence. Repeat with two stacks, then a 121-stop
scan. Compare intervals and drift with an external clock at 10 and 50 ms.
Check maximum channel width and the low-space refusal. With wheels raised
and an independent stop available, verify motor cut-off before a long flush,
at the time limit, on overflow and on Stop. Interrupt a transfer and retry
after reconnecting. Back during a write must leave an incomplete file.
These timing, memory and physical stop checks still require a real brick.
