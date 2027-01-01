"""Deterministic pin graph. A missing word is X, never an implicit pull-down."""

import json
import re
from collections import defaultdict, deque
from dataclasses import asdict, dataclass, field

from .parts import compute, memory, ports, successor, validate


@dataclass
class Part:
    kind: str
    x: int = 0
    y: int = 0
    label: str = ""
    width: int = 1
    value: int = 0
    turn: int = 0
    edge: str = "rise"
    modulus: int = 10
    channel: str = ""


@dataclass
class Design:
    nodes: dict[str, Part] = field(default_factory=dict)
    wires: list[tuple[str, str]] = field(default_factory=list)
    hz: float = 1
    scene: str = "Bench"
    probes: list[str] = field(default_factory=list)

    def add(self, kind, x=0, y=0, **options):
        if len(self.nodes) >= 160:
            raise ValueError("Limit of 160 components")
        key = next(f"U{i}" for i in range(1, 162) if f"U{i}" not in self.nodes)
        self.nodes[key] = Part(kind, x, y, **options)
        return key

    def link(self, source, target):
        if len(self.wires) >= 1024:
            raise ValueError("Limit of 1024 wires")
        self.wires.append((source, target))

    def dump(self):
        return json.dumps(asdict(self), indent=2)

    @classmethod
    def load(cls, text):
        try:
            if len(text) > 256000:
                raise ValueError
            raw = json.loads(text)
            d = cls(**raw)
            if (
                type(d.hz) not in (int, float)
                or d.hz not in (0.25, 0.5, 1, 2, 4, 8, 10)
                or d.scene
                not in ("Bench", "Intersection", "Priority", "Garage", "Elevator", "Railway")
            ):
                raise ValueError
            if not isinstance(d.nodes, dict) or len(d.nodes) > 160:
                raise ValueError
            for k, n in d.nodes.items():
                if not re.fullmatch("U[1-9][0-9]{0,4}", k):
                    raise ValueError
                p = Part(**n)
                validate(p)
                d.nodes[k] = p
            if (
                not isinstance(d.wires, list)
                or len(d.wires) > 1024
                or not isinstance(d.probes, list)
                or len(d.probes) > 32
            ):
                raise ValueError
            for wire in d.wires:
                if not isinstance(wire, list) or len(wire) != 2:
                    raise ValueError
            for pin in d.probes + [s for w in d.wires for s in w]:
                if (
                    not isinstance(pin, str)
                    or not re.fullmatch(r"U[1-9][0-9]{0,4}\.[A-Za-z0-9_]{1,12}", pin)
                    or pin.split(".")[0] not in d.nodes
                ):
                    raise ValueError
            outputs = {k + "." + n for k, p in d.nodes.items() for n in ports(p)[1]}
            inputs = {k + "." + n for k, p in d.nodes.items() for n in ports(p)[0]}
            if (
                any(a not in outputs or b not in inputs for a, b in d.wires)
                or not set(d.probes) <= inputs | outputs
            ):
                raise ValueError
            d.wires = [tuple(w) for w in d.wires]
            return d
        except (TypeError, AttributeError, RecursionError, KeyError, ValueError) as e:
            raise ValueError("Invalid circuit file or component configuration") from e


def word(value, width=1):
    return "X" * width if value is None else f"{value:0{width}b}"


class Engine:
    def __init__(self, design):
        self.design = design
        self.sensors = {}
        self.cycle = self.level = 0
        self.state = {}
        self.next = {}
        self.clocks = {}
        self.values = {}
        self.history = deque(maxlen=512)
        self.compile()
        self.settle()

    def compile(self):
        self.errors = []
        self.ins, self.outs = {}, {}
        self.drivers = {}
        self.order = []
        self.invalid = set()
        deps = {k: set() for k in self.design.nodes}
        for k, p in self.design.nodes.items():
            try:
                validate(p)
                a, b = ports(p)
            except (KeyError, ValueError, TypeError):
                self.errors.append(f"{k} invalid configuration")
                self.invalid.add(k)
                continue
            self.ins.update({f"{k}.{pin}": w for pin, w in a.items()})
            self.outs.update({f"{k}.{pin}": w for pin, w in b.items()})
            if memory(p):
                self.state.setdefault(k, 0)
        feeds = defaultdict(list)
        for source, target in self.design.wires:
            if target not in self.ins or source not in self.outs:
                self.errors.append(f"{source} → {target} invalid terminals")
            if target in self.ins:
                feeds[target].append(source)
        for target, width in self.ins.items():
            choices = feeds[target]
            if len(choices) != 1:
                self.errors.append(
                    f"{target} " + ("multiple drivers" if choices else "unconnected")
                )
                continue
            src = choices[0]
            if self.outs.get(src) != width:
                self.errors.append(f"{target} incompatible width")
                continue
            self.drivers[target] = src
            k = target.split(".")[0]
            if not memory(self.design.nodes[k]):
                deps[k].add(src.split(".")[0])
        while deps:
            ready = [k for k, v in deps.items() if not v]
            if not ready:
                self.errors.append("Combinational loop or dependent path: " + ", ".join(deps))
                break
            for k in ready:
                del deps[k]
            self.order.extend(k for k in ready if k not in self.invalid)
            for d in deps.values():
                d.difference_update(ready)

    def inputs(self, k):
        return {
            pin: self.values.get(self.drivers.get(f"{k}.{pin}"))
            for pin in ports(self.design.nodes[k])[0]
        }

    def propagate(self):
        self.issues = self.errors.copy()
        self.values = dict.fromkeys(self.outs)
        for k in self.order:
            p = self.design.nodes[k]
            outputs = compute(p, self.inputs(k), self.state.get(k), self.level, self.sensors)
            for pin, width in ports(p)[1].items():
                v = outputs.get(pin)
                if type(v) not in (int, bool) or not 0 <= v < 1 << width:
                    v = None
                self.values[f"{k}.{pin}"] = None if v is None else int(v)
                if v is None:
                    self.issues.append(f"{k}.{pin} unknown")
        for t in self.ins:
            self.values[t] = self.values.get(self.drivers.get(t))
        return self.values

    def settle(self):
        """Resolve combinational paths, then commit each clock domain atomically."""
        for _ in range(2 * len(self.state) + 3):
            self.propagate()
            updates = {}
            for k, q in self.state.items():
                p = self.design.nodes[k]
                i = self.inputs(k)
                future = successor(p, i, q)
                self.next[k] = future
                if p.kind.endswith("latch"):
                    updates[k] = future
                else:
                    last = self.clocks.get(k, i["CLK"])
                    now = i["CLK"]
                    self.clocks[k] = now
                    if now is None or last is None:
                        updates[k] = None
                    elif (last, now) == ((0, 1) if p.edge == "rise" else (1, 0)):
                        updates[k] = future
            if all(self.state[k] == v for k, v in updates.items()):
                break
            self.state.update(updates)
        else:
            for k in self.state:
                self.state[k] = None
            self.propagate()
            self.issues.append("Unstable clock or latch feedback")
        self.capture()
        return self.values

    def capture(self):
        frame = (self.cycle, self.level, dict(self.values))
        if not self.history or self.history[-1] != frame:
            self.history.append(frame)

    def half(self):
        self.level ^= 1
        if self.level:
            self.cycle += 1
        self.settle()

    def step(self):
        for _ in range(2):
            self.half()
