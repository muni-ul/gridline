"""Editable diagrams built from the same primitives as a blank sheet."""

from .circuit import Design


def adder():
    d = Design()
    for kind, x, y, label, value in [
        ("Switch", 80, 100, "A", 1),
        ("Switch", 80, 240, "B", 0),
        ("Switch", 80, 400, "Carry in", 1),
        ("XOR", 300, 100, "A ⊕ B", 0),
        ("AND", 300, 280, "Generate", 0),
        ("XOR", 540, 100, "Sum bit", 0),
        ("AND", 540, 400, "Propagate", 0),
        ("OR", 740, 280, "Carry bit", 0),
        ("LED", 940, 100, "Sum", 0),
        ("LED", 940, 280, "Carry out", 0),
    ]:
        d.add(kind, x, y, label=label, value=value)
    for n, targets in enumerate(
        ["4.A 5.A", "4.B 5.B", "6.B 7.B", "6.A 7.A", "8.A", "9.A", "8.B", "10.A"], 1
    ):
        for t in targets.split():
            d.link(f"U{n}.Y", "U" + t)
    d.probes = ["U1.Y", "U2.Y", "U3.Y", "U6.Y", "U8.Y"]
    return d


EXAMPLES = {"Full adder": adder}


def decade():
    d = Design()
    for k, x, y in [
        ("Clock", 80, 340),
        ("HIGH", 80, 80),
        ("Switch", 80, 210),
        ("Mod-N", 340, 210),
        ("BCD7", 560, 210),
        ("Seven segment", 790, 210),
    ]:
        d.add(k, x, y, width=4 if k == "Mod-N" else 1, label="Reset" if k == "Switch" else "")
    for a, b in [
        ("1.Y", "4.CLK"),
        ("2.Y", "4.EN"),
        ("3.Y", "4.RST"),
        ("4.Q", "5.A"),
        ("5.Y", "6.A"),
    ]:
        d.link("U" + a, "U" + b)
    d.probes = ["U1.Y", "U3.Y", "U4.Q", "U5.Y"]
    return d


EXAMPLES["Decade counter"] = decade


class Builder:
    def __init__(self, name):
        self.d = Design(scene=name)

    def node(self, kind, x, y, sources=None, **kw):
        k = self.d.add(kind, x, y, **kw)
        for pin, src in (sources or {}).items():
            self.d.link(src if "." in src else src + ".Y", k + "." + pin)
        return k

    def sensor(self, channel, x, y, w=1):
        return self.node("Sensor", x, y, channel=channel, width=w)

    def output(self, ch, x, y, src, w=1):
        self.node("Actuator", x, y, {"A": src}, channel=ch, width=w)
        self.d.probes.append(src if "." in src else src + ".Y")


def intersection():
    b = Builder("Intersection")
    clk = b.node("Clock", 80, 80)
    en = b.node("HIGH", 80, 200)
    rst = b.node("Switch", 80, 320, label="Reset")
    count = b.node(
        "Mod-N",
        290,
        200,
        {"CLK": clk, "EN": en, "RST": rst},
        width=5,
        modulus=18,
        label="Phase timer",
    )
    threshold = b.node("Bus", 290, 380, width=5, value=9, label="Boundary")
    comp = b.node("Compare", 500, 220, {"A": count + ".Q", "B": threshold}, width=5)
    inv = b.node("NOT", 700, 330, {"A": comp + ".LT"})
    b.output("Grant NS", 910, 120, comp + ".LT")
    b.output("Grant EW", 910, 330, inv)
    b.d.probes.insert(0, count + ".Q")
    return b.d


def priority():
    b = Builder("Priority")
    ns = b.sensor("NS ambulance", 80, 90)
    ew = b.sensor("EW ambulance", 80, 310)
    inv = b.node("NOT", 280, 90, {"A": ns})
    inhibit = b.node("LOW", 280, 440)
    mux = b.node("Mux2", 490, 280, {"D0": inhibit, "D1": ew, "S": inv})
    b.output("Priority NS", 740, 90, ns)
    b.output("Priority EW", 740, 280, mux)
    return b.d


EXAMPLES.update({"Traffic sequencer": intersection, "Emergency selector": priority})


def garage():
    b = Builder("Garage")
    enter = b.sensor("Entry pulse", 80, 80)
    leave = b.sensor("Exit pulse", 80, 210)
    enable = b.node("OR", 300, 80, {"A": enter, "B": leave})
    rst = b.node("LOW", 300, 300)
    clk = b.node("Clock", 300, 420)
    q = (
        b.node(
            "Up/down",
            510,
            210,
            {"EN": enable, "DOWN": leave, "RST": rst, "CLK": clk},
            width=4,
            label="Occupied",
        )
        + ".Q"
    )
    limit = b.node("Bus", 510, 420, width=4, value=8, label="Capacity")
    comp = b.node("Compare", 720, 320, {"A": q, "B": limit}, width=4)
    display = b.node("BCD7", 720, 90, {"A": q})
    b.output("Segments", 940, 90, display, 7)
    b.output("Permit", 940, 320, comp + ".LT")
    b.d.probes = [enter + ".Y", leave + ".Y", q, comp + ".LT"]
    return b.d


def elevator():
    b = Builder("Elevator")
    calls = b.sensor("Calls", 80, 60, 4)
    served = b.sensor("Served", 80, 300, 4)
    mask = b.node("NOT", 270, 300, {"A": served}, width=4)
    en = b.node("HIGH", 430, 410)
    rst = b.node("LOW", 430, 520)
    clk = b.node("Clock", 430, 630)
    register = b.node(
        "Register", 640, 300, {"EN": en, "RST": rst, "CLK": clk}, width=4, label="Requests"
    )
    hold = b.node("AND", 420, 200, {"A": register + ".Q", "B": mask}, width=4)
    data = b.node("OR", 630, 80, {"A": hold, "B": calls}, width=4)
    b.d.link(data + ".Y", register + ".D")
    priority = b.node("Priority4", 850, 200, {"A": register + ".Q"})
    floor = b.sensor("Floor", 850, 460, 2)
    cmp = b.node("Compare", 1050, 380, {"A": floor, "B": priority}, width=2)
    for y, pin, ch in [(130, "LT", "Up"), (360, "EQ", "Open"), (590, "GT", "Down")]:
        gate = b.node("AND", 1260, y, {"A": priority + ".V", "B": cmp + "." + pin})
        b.output(ch, 1460, y, gate)
    b.d.probes = [calls + ".Y", register + ".Q", priority + ".Y", floor + ".Y"]
    return b.d


def railway():
    b = Builder("Railway")
    approaching = b.sensor("Approach", 80, 90)
    busy = b.sensor("Track busy", 80, 270)
    danger = b.node("OR", 320, 180, {"A": approaching, "B": busy})
    switch = b.node("Switch", 320, 360, label="Manual hold")
    lower = b.node("OR", 570, 220, {"A": danger, "B": switch})
    b.output("Lower", 780, 120, lower)
    b.output("Warning", 780, 330, lower)
    b.d.probes = [approaching + ".Y", busy + ".Y", switch + ".Y", lower + ".Y"]
    return b.d


EXAMPLES.update({"Parking garage": garage, "Elevator dispatch": elevator, "Railway gate": railway})
