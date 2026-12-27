"""Compile and simulate Python lessons for LEGO Mindstorms EV3."""

from pathlib import Path

from .language import from_python, validate
from .machine import Machine, Simulator


class Lesson:
    """A validated EV3 lesson. Student source is parsed without executing it."""

    def __init__(self, program):
        self.program = validate(program)

    @classmethod
    def from_python(cls, source):
        return cls(from_python(source))

    def simulate(self, inputs=None, seconds=10, seed=None):
        if not .001 <= seconds <= 60:
            raise ValueError("Choose 0.001 to 60 seconds of simulation")
        return Machine(self.program, Simulator(inputs), seed).run(seconds)

    def robot(self, *, capture=None):
        if capture is not None:
            from .native import NativeLesson
            return NativeLesson(self.program, capture)
        from .compiler import build
        return build(self.program)

    def compile(self):
        return self.robot().compile()

    def save(self, path):
        Path(path).write_bytes(self.compile())
