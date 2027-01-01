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
