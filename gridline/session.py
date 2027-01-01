"""Session state, replay history and an integer wall-to-logical clock adapter."""

from collections import deque
from dataclasses import asdict

from .controller import compile_controller, reference
from .network import Event, reset, step

CHAPTERS = [
    ("Follow J-01", "Follow the selected crossing. The two axes take turns on green."),
    (
        "Build a queue",
        "Five cars were added from each side of the east–west road. A stopped queue raises a detector bit.",
    ),
    ("Inspect clearance", "Yellow blocks new entries. All red gives admitted cars time to clear."),
    (
        "Give priority",
        "An ambulance requests every junction along its route. Priority still respects clearance.",
    ),
    (
        "Measure the result",
        "Compare completions, waiting and unfinished demand under the same arrivals.",
    ),
    (
        "Read the register",
        "Q holds the phase. D predicts the next state if the sampled inputs hold.",
    ),
]


def chapter(tick):
    return sum(tick >= t for t in (15, 30, 45, 75, 101))


class Clock:
    def __init__(self):
        self.remainder = 0

    def elapse(self, nanoseconds, speed):
        self.remainder += nanoseconds * int(speed * 2)
        ticks, self.remainder = divmod(self.remainder, 2_000_000_000)
        return ticks


class Session:
    def __init__(self, warm=0):
        self.definition = reference()
        self.mode = "adaptive"
        self.preset = "mixed"
        self.seed = 24
        self.reset()
        for _ in range(warm):
            self.advance()

    def reset(self, *, demo=False, definition=None):
        if definition is not None:
            program = compile_controller(definition)
            self.definition = definition
        else:
            program = compile_controller(self.definition)
        self.program = program
        self.world = reset(self.preset, self.seed, self.mode, program)
        self.demo = demo
        self.trace = deque([(0, self.world.junctions)], maxlen=600)
        self.log = deque([(0, 0, "Reset to all red")], maxlen=150)
        self.pending = []
        self.history = []
        self.start_mode = self.mode
        self.clock = Clock()

    def schedule(self, kind, junction=0, value="", count=1):
        e = Event(self.world.tick + 1, kind, junction, value, count, 1000 + len(self.pending))
        self.pending.append(e)
        if kind == "mode":
            self.mode = value

    def advance(self):
        if self.demo:
            if self.world.tick == 14:
                for d in ("E", "W"):
                    self.schedule("arrival", 0, d, 5)
            if self.world.tick == 44:
                self.schedule("ambulance", 0, "W")
        due = [e for e in self.pending if e.tick == self.world.tick + 1]
        self.world, entries = step(self.world, due, self.program)
        self.mode = self.world.mode
        self.history.extend(due)
        self.pending = [e for e in self.pending if e.tick > self.world.tick]
        self.trace.append((self.world.tick, self.world.junctions))
        self.log.extendleft(entries)

    def replay(self):
        events = self.history[:]
        self.mode = self.start_mode
        self.reset()
        self.pending = events

    def record(self):
        return dict(
            seed=self.seed,
            preset=self.preset,
            mode=self.start_mode,
            tick=self.world.tick,
            definition=self.definition,
            events=[asdict(e) for e in self.history],
        )
