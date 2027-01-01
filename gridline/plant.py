"""Sample circuit outputs at a rising edge before advancing an isolated physical plant."""

from dataclasses import replace

from .controller import evaluate_controller
from .machines import MACHINES
from .network import Event, reset, sample, step

# Sensor and actuator names map to unsigned word widths.
ROAD = {
    "NS queue": 1,
    "EW queue": 1,
    "NS ambulance": 1,
    "EW ambulance": 1,
    "Zone clear": 1,
    "NS green": 1,
    "EW green": 1,
}
MAPS = {
    **{name: (m.inputs, m.outputs) for name, m in MACHINES.items()},
    "Bench": ({}, {}),
    "Intersection": (ROAD, {"Grant NS": 1, "Grant EW": 1}),
    "Priority": (ROAD, {"Priority NS": 1, "Priority EW": 1}),
}


class Plant:
    def __init__(self, e):
        self.e = e
        self.name = e.design.scene
        self.message = ""
        self.events = []
        self.sent = {}
        self.machine = MACHINES[self.name]() if self.name in MACHINES else None
        self.world = None
        if self.name in ("Intersection", "Priority"):
            self.world = reset()
        if self.name != "Bench":
            e.history.clear()
        self.sync()

    def sync(self):
        if self.machine:
            self.e.sensors = self.machine.sensors()
        if self.world:
            w = self.world
            i = next(sample(w.vehicles, w.junctions, w.tick, {}))
            c = w.junctions[0].c
            self.e.sensors = dict(
                zip(
                    ROAD,
                    [
                        i.ns_sensor,
                        i.ew_sensor,
                        i.ns_emergency,
                        i.ew_emergency,
                        i.clear,
                        c.lamps[0] == "G",
                        c.lamps[1] == "G",
                    ],
                    strict=True,
                )
            )
        self.e.settle()

    def commands(self):
        signals = {}
        for ch, width in MAPS[self.name][1].items():
            drivers = [
                self.e.values.get(k + ".A")
                for k, p in self.e.design.nodes.items()
                if p.kind == "Actuator" and p.channel == ch and p.width == width
            ]
            signals[ch] = drivers[0] if len(drivers) == 1 else None
        return signals

    def trigger(self, key):
        if self.machine:
            self.machine.trigger(key)
            self.sync()
        if self.world:
            self.events.append(
                Event(
                    self.world.tick + 1,
                    "ambulance" if key.startswith("Amb") else "arrival",
                    0,
                    key[-1],
                    1 if key.startswith("Amb") else 5,
                )
            )

    def road(self, p, c, i, mode):
        a, b = self.sent.values()
        if c.fault:
            return c
        if a is None or b is None or (a and b):
            problem = "Conflicting grants" if a and b else "Missing or unknown command"
            return replace(
                evaluate_controller(
                    p, c, replace(i, injection="conflict" if a and b else "occupied"), mode
                ),
                reason=problem,
            )
        if self.name == "Priority":
            return evaluate_controller(
                p,
                c,
                replace(
                    i,
                    ns_emergency=bool(a and i.ns_emergency),
                    ew_emergency=bool(b and i.ew_emergency),
                ),
                mode,
            )
        # Circuit selects the served axis. The original minimum green, occupancy
        # watchdog, yellow and all-red transitions remain mandatory.
        inputs = replace(
            i,
            ns_sensor=False,
            ew_sensor=False,
            ns_emergency=bool(a or not b),
            ew_emergency=bool(b or not a),
        )
        nxt = evaluate_controller(p, c, inputs, mode)
        if (
            c.phase in (2, 5)
            and not nxt.fault
            and nxt.phase != c.phase
            and not (b if c.phase == 2 else a)
        ):
            return replace(c, elapsed=c.elapsed + 1, blocked=0, d=c.q, reason="Awaiting grant")
        if nxt.reason == "Ambulance priority":
            nxt = replace(nxt, reason="Circuit grant")
        return nxt

    def advance(self):
        self.e.half()
        if not self.e.level or self.name == "Bench":
            return
        self.sent = self.commands()
        if self.machine:
            self.message = self.machine.tick(self.sent)
            if None in self.sent.values():
                self.message = "Missing, duplicate or unknown command · " + self.message
        if self.world:
            self.world, _ = step(self.world, self.events, control=self.road)
            self.events.clear()
            c = self.world.junctions[0].c
            self.message = ("Locked red · reset circuit · " if c.fault else "") + c.reason
        self.sync()
