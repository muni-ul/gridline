"""Challenge fixtures evaluate the submitted graph on independent deterministic trials."""

from copy import deepcopy
from itertools import product

from .circuit import Design, Engine
from .examples import Builder, elevator, garage, intersection
from .parts import KINDS, SEGMENTS
from .plant import Plant

TASKS = {
    "Gate multiplexer": (
        "Select A when S is 0 and B when S is 1. Drive LED Y.",
        "Use AND, OR and NOT to form two mutually exclusive paths.",
    ),
    "Decade with flip-flops": (
        "Count 0 through 9 on rising edges. Drive a four-bit Display Y.",
        "Toggle bit 0 every time. Inhibit bit 1 when bit 3 is high.",
    ),
    "Decoder tree": (
        "Decode bus A into 16-bit Display Y. Only bit A may be high.",
        "Split A into two pairs. Decode the upper pair to enable four lower decoders.",
    ),
    "Segment driver": (
        "Decode bus A into seven-bit Display Y, abcdefg from MSB. Blank 10–15.",
        "Decode digits then OR together the digits that use each segment.",
    ),
    "Parking capacity": (
        "Count accepted entries and exits. Close at eight and display the count.",
        "Latch entry and exit pulses into an enabled up/down counter.",
    ),
    "Intersection FSM": (
        "Alternate one-hot grants. Hold NS first and switch every nine edges.",
        "Compare a modulo-18 phase count with nine.",
    ),
    "Lift requests": (
        "Retain calls, visit the highest requested floor first and open once at each stop.",
        "Clear served bits before merging new calls into a request register.",
    ),
}
MUX, MOD, DEC, SEG, PARK, ROAD, LIFT = TASKS
PLANTS = {PARK: garage, ROAD: intersection, LIFT: elevator}


def allowed(task):
    basic = set(KINDS["Logic"] + ["HIGH", "LOW", "Split", "Join", "LED", "Display", "Probe"])
    if task == MUX:
        return basic | {"Switch"}
    if task == MOD:
        return basic | {"Clock", "D FF", "T FF", "JK FF", "SR FF"}
    if task == DEC:
        return basic | {"Bus", "Decoder2", "Decoder3"}
    if task == SEG:
        return basic | {"Bus", "Decoder4", "Decoder2", "Decoder3", "Mux2", "Mux4"}
    return set(sum(KINDS.values(), []))


def starter(task):
    if task in PLANTS:
        d = PLANTS[task]()
        d.nodes = {k: p for k, p in d.nodes.items() if p.kind in ("Sensor", "Actuator", "Clock")}
        d.probes = []
        d.wires = []
        return d
    d = Design()
    if task == MUX:
        for j, k in enumerate("ABS"):
            d.add("Switch", 80, 90 + 140 * j, label=k)
    elif task == MOD:
        d.add("Clock", 80, 160)
    else:
        d.add("Bus", 80, 160, width=4, label="A")
    out = d.add(
        "LED" if task == MUX else "Display",
        960,
        210,
        label="Y",
        width={MUX: 1, MOD: 4, DEC: 16, SEG: 7}[task],
    )
    d.probes = [out + ".A"]
    return d


def vectors(task):
    if task == MUX:
        return [(v, v[v[2]]) for v in product(range(2), repeat=3)]
    if task == DEC:
        return [((v,), 1 << v) for v in range(16)]
    if task == SEG:
        return [((v,), SEGMENTS[v] if v < 10 else 0) for v in range(16)]
    return []


def check(task, design):
    d = deepcopy(design)
    bad = {p.kind for p in d.nodes.values()} - allowed(task)
    if bad:
        return False, "Unavailable: " + ", ".join(sorted(bad))
    if task in PLANTS:
        return run_plant(task, d)
    e = Engine(d)
    if e.issues:
        return False, e.issues[0]
    labels = {}
    for k, p in d.nodes.items():
        if p.label in ("A", "B", "S", "Y"):
            if p.label in labels:
                return False, "Duplicate label " + p.label
            labels[p.label] = k
    for p in starter(task).nodes.values():
        if not p.label:
            continue
        node = d.nodes.get(labels.get(p.label))
        if node is None or (node.kind, node.width) != (p.kind, p.width):
            return False, "Missing or incorrect terminal " + p.label
    y = labels["Y"] + ".A"
    if task == MOD:
        for t in range(31):
            if e.values[y] != t % 10:
                return False, f"Cycle {t} expected {t % 10}, got {e.values[y]}"
            e.step()
        return True, "31 states verified"
    cases = vectors(task)
    for v, expected in cases:
        for key, val in zip("ABS", v, strict=False):
            d.nodes[labels[key]].value = val
        e.settle()
        if e.values[y] != expected:
            return False, f"Input {v} expected {expected}, got {e.values[y]}"
    return True, f"{len(cases)} vectors passed"


def run_plant(task, d):
    if d.scene != PLANTS[task]().scene:
        return False, "Select the matching environment"
    for trial in range(2):
        p = Plant(Engine(d))
        if p.e.issues:
            return False, p.e.issues[0]
        floors = [3, 1] if not trial else [2, 0]
        if task == LIFT:
            for f in floors:
                p.trigger("L" + str(f + 1))
        for t in range(1, 38):
            if task == PARK:
                if t in (range(1, 11) if not trial else (1, 3, 6, 8, 11)):
                    p.trigger("Arrival")
                if t in (14, 15, 16, 21):
                    p.trigger("Departure")
                occupancy = p.machine.parked
            p.advance()
            p.advance()
            if None in p.sent.values() or p.e.issues:
                return False, f"Unknown or missing signal on edge {t}"
            if task == PARK:
                if p.sent != {"Permit": int(occupancy < 8), "Segments": SEGMENTS[occupancy]}:
                    return False, f"Edge {t} must display {occupancy} and permit below eight"
            elif task == ROAD:
                ns = int(t % 18 < 9)
                if list(p.sent.values()) != [ns, 1 - ns] or p.world.junctions[0].c.fault:
                    return False, f"Edge {t} expected NS {ns}, EW {1 - ns}"
            else:
                if "Interlock" in p.message or "limit" in p.message:
                    return False, f"Edge {t} · {p.message}"
                if p.machine.open:
                    if not floors or floors.pop(0) != p.machine.floor:
                        return False, f"Unexpected stop on edge {t}"
                if t == 16 and floors:
                    return False, "Missing a requested stop by edge 16"
        if task == ROAD:
            break
    return True, ("37" if task == ROAD else "74") + " physical cycles verified"


def solution(task):
    if task in PLANTS:
        return PLANTS[task]()
    b = Builder("Bench")
    b.d = starter(task)
    d = b.d
    if task == MUX:
        inv = b.node("NOT", 280, 380, {"A": "U3"})
        a = b.node("AND", 500, 90, {"A": "U1", "B": inv})
        c = b.node("AND", 500, 270, {"A": "U2", "B": "U3"})
        y = b.node("OR", 730, 210, {"A": a, "B": c})
        d.link(y + ".Y", "U4.A")
        return d
    if task == MOD:
        one = b.node("HIGH", 80, 40)
        zero = b.node("LOW", 80, 300)
        q = [
            b.node("T FF", 660, 80 + j * 190, {"CLK": "U1", "EN": one, "RST": zero})
            for j in range(4)
        ]
        inv = b.node("NOT", 260, 130, {"A": q[3] + ".Q"})
        t1 = b.node("AND", 460, 210, {"A": q[0] + ".Q", "B": inv})
        t2 = b.node("AND", 460, 360, {"A": q[0] + ".Q", "B": q[1] + ".Q"})
        both = b.node("AND", 250, 460, {"A": q[1] + ".Q", "B": q[2] + ".Q"})
        enable = b.node("OR", 250, 620, {"A": both, "B": q[3] + ".Q"})
        t3 = b.node("AND", 460, 650, {"A": q[0] + ".Q", "B": enable})
        for src, dst in zip([one, t1, t2, t3], q, strict=True):
            d.link(src + ".Y", dst + ".T")
        bits = [v + ".Q" for v in q]
        width = 4
    if task == DEC:
        sp = b.node("Split", 280, 200, {"A": "U1"}, width=4)
        low = b.node("Join", 490, 90, {"B0": sp + ".B0", "B1": sp + ".B1"}, width=2)
        hi = b.node("Join", 490, 340, {"B0": sp + ".B2", "B1": sp + ".B3"}, width=2)
        en = b.node("HIGH", 490, 510)
        bank = b.node("Decoder2", 730, 380, {"A": hi, "EN": en})
        bits = []
        for j in range(4):
            decoder = b.node("Decoder2", 950, 90 + 170 * j, {"A": low, "EN": bank + f".Y{j}"})
            bits.extend(decoder + f".Y{n}" for n in range(4))
        width = 16
    if task == SEG:
        en = b.node("HIGH", 80, 380)
        digit = b.node("Decoder4", 290, 350, {"A": "U1", "EN": en})
        bits = []
        for i in range(7):
            lines = [digit + f".Y{n}" for n, v in enumerate(SEGMENTS[:10]) if v & (1 << i)]
            y = lines[0]
            for j, src in enumerate(lines[1:]):
                y = b.node("OR", 500 + j * 170, 80 + i * 126, {"A": y, "B": src})
            bits.append(y)
        width = 7
    x = {MOD: 880, DEC: 1210, SEG: 1650}[task]
    join = b.node("Join", x, 380, {f"B{n}": src for n, src in enumerate(bits)}, width=width)
    d.nodes["U2"].x = x + 230
    d.nodes["U2"].y = 380
    d.link(join + ".Y", "U2.A")
    return d
