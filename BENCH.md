# First sensor checks

Start with sound only. The three built-in lessons use the EV3 display and
speaker. None issues motor commands. The earlier `TouchTurn` demo **does**
move a motor and is outside these checks.

## 1. Rehearse without a brick

```sh
python rehearse.py
python rehearse.py buttons --samples 0 100 0
python rehearse.py touch --nxt --samples 100 0 100
python rehearse.py light --samples 70 35 34
```

Each number is a percentage for one sensor read. The last number repeats
until the lesson ends. For example, `light --samples 35` times out and
`light --samples 35 34` succeeds. With no arguments, the tool compares
14 scripted cases to expected tones and messages, including faults.
An unexpected result exits nonzero. A custom run simply displays the outcome.

[The offline trace](vm_trace.py) follows instructions in the actual compiled
file in memory. The digest identifies the bytes to compare with the build.
This simulation does not measure sensor calibration, physical timing,
Bluetooth behavior or screen and speaker output.

## 2. Prepare the brick when available

Use [the Windows setup](README.md#transfer-from-windows). Set `$id` locally.
Keep EV3 Classroom disconnected. Before testing, check that the intended
sensor appears on the right input.

```powershell
.\.venv\Scripts\python.exe inspect_brick.py $id --watch
```

Move the button or change the surface. Note the reported type, mode and
value. The inspector preserves the current mode, so a color sensor may
initially display a color name. Stop watching with Ctrl+C before launching
a lesson. The light lesson requests reflected-light mode.

## 3. Compare live and menu launches

```powershell
.\.venv\Scripts\python.exe lesson.py --buttons --live $id
```

After the PC reports completion, repeat from **File Navigation → PyRBF →
Lesson**. For the other rows substitute `--touch` or `--light`. To store a
lesson without starting it use `--upload $id` in place of `--live $id`.
Each transfer uses the same replaceable `PyRBF/Lesson.rbf`. Keep other
work under a different name.

| Lesson | Hardware | Try | Expected result |
| --- | --- | --- | --- |
| `--buttons` | EV3 touch on 1, then NXT touch 53793 on 1 | Keep released for one run and held for another | Three 440 Hz notes when released, three 880 Hz notes when held |
| `--touch` | Each touch sensor on 1 | Start held, release, then press again within five seconds | 440 Hz, then 880 Hz only after the new press |
| `--touch` | Either touch sensor on 1 | Stay held or released throughout | 440 Hz, then a low 262 Hz tone and “Touch timeout on 1” |
| `--touch` | Port 1 empty | Run once | 440 Hz, then 262 Hz and “No touch on port 1” |
| `--light` | EV3 color on 3 | Start bright, then move over a dark surface | 440 Hz, then 880 Hz when the value falls below 35% |
| `--light` | EV3 color on 3 | Keep readings at or above 35% | 440 Hz, then 262 Hz and “Light timeout on 3” |

A fault should give the same message on the brick and in live output.

### NXT sensors

The first readings are in the [log](#log-of-tests-on-a-real-ev3). The full
list, with sound and screen only and no motors:

1. Run `inspect_brick.py` with `--watch`. The light sensor 55969, ultrasonic
   53792 and temperature probe bb0802 should show up under their names.
2. Repeat both `--light` rows with the NXT light sensor on 3. Note its values
   on the bright and the dark surface next to those of the EV3 color sensor.
3. In Studio, write `robot.distance(4, 'cm')` to the screen in a loop. Compare
   10, 30, 100 and 200 cm with a ruler, for the NXT and the EV3 sensor. Point
   it at nothing and look for 255. Then switch on a second one nearby.
4. Do the same with `robot.temperature(1)`. Put all three probes together on
   1, 2 and 3. They should agree within about a degree, and swapping ports
   should not change that. Try room temperature, a warm hand and ice water.
5. Record all three for ten minutes and check the times and decimals in the CSV.
6. Start a lesson within a second of plugging in a probe. The EV3 needs a
   moment to identify it, so “Check sensor” is expected.

Restore the default two-note lesson after testing if `lesson()` is still
the original chime. Check the preview before uploading any edited copy.

```powershell
.\.venv\Scripts\python.exe lesson.py --upload $id
```

## Record actual results on the PR

Copy one row for each observation. Do not include the Bluetooth ID.
Keep simulated outcomes separate from physical observations.

| Commit / lesson digest | Firmware | Sensor and port | Live result | Menu result | Notes |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

## Log of tests on a real EV3

Studio keeps the [earlier tests](https://github.com/aacchhee/brickstudio/blob/main/STUDIO.md#tested-on-a-real-ev3)
from 26 and 28 December 2026.

### 31 December 2026

All programs were sent from the website. Motors ran only in the beacon tests.

| Tried | Result |
|---|---|
| Reflected light, NXT light sensor on input 3 | 20 on black, 50 on white |
| Distance to a wall, NXT ultrasonic sensor | Reasonable up to about 200 cm, then 255. Jumps between values without a proper wall |
| The same with nothing in front | 255 |
| Two NXT ultrasonic sensors at once, inputs 1 and 4 | Steady and correct side by side at one wall 50 cm away, at 90° and back to back |
| Three NXT temperature sensors, inputs 1 to 3 | The same temperature on all three, rising when held in a hand |
| Recording the three temperatures | CSV downloaded, the column of the sensor held in a hand rises |
| Speed of arrays and dictionaries | 4 × 4 product 7 ms, `solve` with three unknowns 4.8 ms, a change in a dictionary with 50 keys 2.5 ms. `solve` gave 1 and `atan2` 135°, both correct |
| Sets, `deque`, dictionary of lists, a pair as a key, `int("12")`, `gcd`, `pow` with three numbers, `sorted` with `key=` | 2, ABCD, 5, 19, −1 and 135, all correct |

The times are averages of 100 rounds, read from a photo of the screen. More
about them is in [the design](DESIGN.md#tables-dictionaries-and-arrays).

Beacons, with the infrared sensor of SuGO on input 1, its wheels on B and C,
and two remotes with the beacon on, channels 1 and 2:

| Tried | Result |
|---|---|
| Both channels at the same time | Direction and distance of each beacon can be told apart |
| Moving away | Distance grows to 100 at about 200 cm. Farther away it stays at direction 0 and distance 100 |
| Behind a concrete wall | Distance −1 |
| Turning on the spot past one beacon, stops of 40 motor degrees | Average direction −25, −22.6, −9, −2, 6.3, 22, 25. Steady, but not in degrees |
| Left and right | Minus is left and plus is right, as documented |
| Beacon behind the robot | Distance 100, and the direction jumps between −25 and 25 |
| Swinging slowly past one beacon, six times | Straight ahead found again to about 1 motor degree, when both ways are averaged |
| Angle between two beacons about 80° apart, from full turns | 276°, 277° and 283° the long way round, against 280° and 281° from a drawing of the directions on the screen. The second turn missed a beacon once and was corrected by hand |

So use a direction only when the distance is from 0 to 99. A program that
measures an angle should also check that the direction passes 0 steadily,
because it jumps past 0 behind the robot. The angles were read from photos too.

Still untested:

- The EV3 color and ultrasonic sensors next to the NXT ones, to compare the
  numbers
- Three ultrasonic sensors in a closed box
- Three or four beacons at once, and a position worked out from them
- The buttons of the infrared remote with `remote_is`
- Temperature against a thermometer
- The exact times in a recording, a long recording, and most other
  [recording modes](CAPTURE.md#bench-checks)
- The other new parts of Python, which have only run in the test machine
