"""EV3 and NXT hardware type identifiers by device role."""

import ev3_dc as ev

DEVICE_TYPES = {
    "large": (ev.EV3_LARGE_MOTOR,),
    "medium": (ev.EV3_MEDIUM_MOTOR,),
    "motor": (ev.EV3_LARGE_MOTOR, ev.EV3_MEDIUM_MOTOR),
    "touch": (ev.EV3_TOUCH, ev.NXT_TOUCH),
    "color": (ev.EV3_COLOR,),
    "gyro": (ev.EV3_GYRO,),
    "ultrasonic": (ev.EV3_ULTRASONIC, ev.NXT_ULTRASONIC),
    "infrared": (ev.EV3_IR,),
    "light": (ev.EV3_COLOR, ev.NXT_LIGHT),
    "temperature": (ev.NXT_TEMPERATURE,),
}
