# Two-wheel experiments on stock EV3 firmware

Experimental. A real build needs supervised commissioning. Keep a hand on the frame for the passive test, clear the wheels for the direction test and catch the robot when power ends. A rate sensor cannot tell whether a stationary robot is upright.

## Build offline

Use a checked model configuration with the wheel diameter in millimetres and three measured signs. Forward roll and forward pitch are positive. The trial learns the signs from the operator's movements. The ordinary programs use the signs supplied in the settings. Verify them first on this exact build.

```python
from pathlib import Path
from ev3libs.balance import BalanceProgram, balance_test

def make_check(settings):
    Path("Check.rbf").write_bytes(balance_test(settings))

def make_lesson(settings):
    robot = BalanceProgram(settings)
    robot.start_balancing(seconds=15)
    robot.stand_still(2)
    robot.drive(speed=4, steering=3, seconds=2)
    robot.stand_still(3)
    robot.stop_balancing()
    robot.save("Lesson.rbf")
```

The builder writes a standalone program and has no transfer or launch method. The start limit caps the sum of the actions. The program stops at the end of the last action. Timings are seconds. Speed is cm/s, positive steering requests a right turn in power points. A standstill requests zero speed while continuing feedback. Optional `arms` power requires a medium motor and a drive segment of at most half a second. The slower task can read colour and distance for `follow_colors(seconds)` or infrared channel 1 for `remote_control(seconds)`.

## What the brick does

The main VM thread checks the gyro in rate mode, both motor types and encoder counts. It uses the elapsed milliseconds to integrate offset-corrected degrees per second. It adds body rotation to the mean relative wheel rotation, converts to metres, filters speed and accumulates distance relative to the speed request. A slow leak limits bias buildup. The four gains multiply estimated pitch, pitch rate, distance error and speed. A small opposing power step starts a lean in the requested direction. The output scales with measured battery voltage and clips independently on each side.

A second VM thread publishes action targets and monitors the main heartbeat. Neither sensor settling nor file writing occurs in active feedback. A trial stores every fifth sample in RAM and rewrites the project's Run.csv only with the motors stopped. Save earlier logs before starting. The 12 ms target is unmeasured on a brick.

Each output uses a 40 ms unregulated TIME_POWER command with zero ramps and coast on expiry. The motor driver must remain operational. The second thread can stop a delayed writer. Each pulse has clock checks on both sides. If the entire VM is suspended exactly between a check and its write, one pulse can still issue on resumption before the next check stops it. These are software protections, with no guarantee against firmware or driver failure. A forced program exit can skip the screen and log. Identical valid samples cannot always be distinguished from fresh stationary data. Mechanical coasting continues after power is removed.

## Design references

- [Laurens Valk's EV3 tutorial](https://robotsquare.com/2014/07/01/tutorial-ev3-self-balancing-robot/) for physical setup, support and commissioning.
- [Pybricks Gyro Boy](https://pybricks.com/ev3-micropython/examples/gyro_boy.html) for the rate and encoder feedback concept and a timing comparison.

The controller and bytecode generation were written independently. Existing lesson compilation and wheel commands are unchanged.
