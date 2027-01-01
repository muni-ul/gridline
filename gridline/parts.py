"""Port definitions and word-level functions for the schematic library."""

KINDS = {
    "Sequential": [
        "D FF",
        "JK FF",
        "T FF",
        "SR FF",
        "D latch",
        "SR latch",
        "Register",
        "Shift",
        "Counter",
        "Mod-N",
        "Up/down",
    ],
    "Sources": ["Clock", "Switch", "Button", "HIGH", "LOW", "Bus", "Sensor"],
    "Logic": ["AND", "OR", "NOT", "NAND", "NOR", "XOR", "XNOR"],
    "Routing": [
        "Mux2",
        "Mux4",
        "Mux8",
        "Demux2",
        "Demux4",
        "Demux8",
        "Encoder4",
        "Encoder8",
        "Priority4",
        "Priority8",
        "Decoder2",
        "Decoder3",
        "Decoder4",
        "Split",
        "Join",
    ],
    "Arithmetic": ["Half adder", "Full adder", "Compare", "BCD7"],
    "Outputs": ["LED", "Display", "Actuator", "Probe", "Seven segment", "Traffic light"],
}


def validate(p):
    if p.kind not in sum(KINDS.values(), []) or p.edge not in ("rise", "fall"):
        raise ValueError
    if any(type(v) is not int for v in (p.x, p.y, p.width, p.value, p.modulus, p.turn)):
        raise ValueError
    if (
        max(abs(p.x), abs(p.y)) > 100000
        or not 1 <= p.width <= 16
        or not 0 <= p.value < 1 << p.width
        or p.turn not in range(4)
        or (
            p.kind
            in (
                "D FF",
                "JK FF",
                "T FF",
                "SR FF",
                "SR latch",
                "D latch",
                "Switch",
                "Button",
                "Clock",
            )
            and p.width != 1
        )
        or (p.kind == "Mod-N" and p.modulus > 1 << p.width)
        or not 2 <= p.modulus <= 65536
    ):
        raise ValueError
    if any(
        not isinstance(v, str) or len(v) > 32 or not v.isprintable() for v in (p.label, p.channel)
    ):
        raise ValueError


SEGMENTS = (126, 48, 109, 121, 51, 91, 95, 112, 127, 123, 119, 31, 78, 61, 79, 71)


def memory(p):
    return p.kind in KINDS["Sequential"]


def ports(p):
    k, w = p.kind, p.width
    out = {"Y": w}
    if memory(p):
        if k == "SR latch":
            return {"S": 1, "R": 1}, {"Q": 1}
        data = {
            "D FF": {"D": 1},
            "D latch": {"D": 1},
            "Register": {"D": w},
            "Shift": {"D": 1},
            "JK FF": {"J": 1, "K": 1},
            "SR FF": {"S": 1, "R": 1},
            "T FF": {"T": 1},
            "Up/down": {"DOWN": 1},
        }.get(k, {})
        return {**data, "EN": 1, "RST": 1, **({} if k == "D latch" else {"CLK": 1})}, {"Q": w}
    if k in KINDS["Sources"]:
        return {}, out
    if k in KINDS["Outputs"]:
        return {"A": {"Seven segment": 7, "Traffic light": 3, "LED": 1}.get(k, w)}, {}
    if k == "Split":
        return {"A": w}, {f"B{n}": 1 for n in range(w)}
    if k == "Join":
        return {f"B{n}": 1 for n in range(w)}, out
    if k == "BCD7":
        return {"A": 4}, {"Y": 7}
    if k in ("Full adder", "Half adder"):
        return ({"A": 1, "B": 1, "Cin": 1} if k == "Full adder" else {"A": 1, "B": 1}), {
            "Sum": 1,
            "C": 1,
        }
    if k == "Compare":
        return {"A": w, "B": w}, {"LT": 1, "EQ": 1, "GT": 1}
    if k in KINDS["Routing"]:
        n = int(k[-1])
        sel = n.bit_length() - 1
        if k.startswith("Mux"):
            return {**{f"D{j}": w for j in range(n)}, "S": sel}, out
        if k.startswith("Demux"):
            return {"A": w, "S": sel}, {f"Y{j}": w for j in range(n)}
        if k.startswith("Decoder"):
            return {"A": n, "EN": 1}, {f"Y{j}": 1 for j in range(1 << n)}
        return {"A": n}, {"Y": sel, "V": 1}
    return ({"A": w} if k == "NOT" else {"A": w, "B": w}), out


def compute(p, i, q, clock, sensors):
    k = p.kind
    if memory(p):
        return {"Q": q}
    if k == "Clock":
        return {"Y": clock}
    mask = (1 << p.width) - 1
    if k in KINDS["Sources"]:
        return {"Y": {"Sensor": sensors.get(p.channel), "HIGH": mask, "LOW": 0}.get(k, p.value)}
    if k in KINDS["Outputs"]:
        return {}
    a, b = i.get("A"), i.get("B")
    if k.startswith("Mux"):
        return {"Y": i.get(f"D{i['S']}")}
    if k.startswith("Demux") and i["S"] is not None:
        return {pin: a if pin == f"Y{i['S']}" else 0 for pin in ports(p)[1]}
    if k.startswith("Decoder") and (i["EN"] == 0 or (i["EN"] == 1 and a is not None)):
        return {pin: int(pin == f"Y{a}" and i["EN"]) for pin in ports(p)[1]}
    if None in i.values():
        return {}
    if k == "Split":
        return {f"B{n}": a >> n & 1 for n in range(p.width)}
    if k == "Join":
        return {"Y": sum(i[f"B{n}"] << n for n in range(p.width))}
    if k.startswith(("Encoder", "Priority")):
        if not k.startswith("Priority") and a.bit_count() > 1:
            return {"Y": None, "V": 0}
        return {"Y": max(0, a.bit_length() - 1), "V": bool(a)}
    if k.endswith("adder"):
        total = sum(i.values())
        return {"Sum": total & 1, "C": total >> 1}
    if k == "Compare":
        return {"LT": a < b, "EQ": a == b, "GT": a > b}
    if k == "BCD7":
        return {"Y": SEGMENTS[a] if a < 10 else 0}
    if k == "NOT":
        return {"Y": mask ^ a}
    result = {"AND": a & b, "OR": a | b, "XOR": a ^ b}
    return {
        "Y": result[k]
        if k in result
        else mask ^ result[{"NAND": "AND", "NOR": "OR", "XNOR": "XOR"}[k]]
    }


def successor(p, i, q):
    """Predict the stored word on the next active edge (or transparent level)."""
    k = p.kind
    if k == "SR latch":
        if None in i.values() or i["S"] and i["R"]:
            return None
        return 1 if i["S"] else 0 if i["R"] else q
    if i["RST"] == 1:
        return 0
    if i["RST"] is None or i["EN"] is None:
        return None
    if not i["EN"]:
        return q
    if any(v is None for name, v in i.items() if name != "CLK"):
        return None
    if k in ("D FF", "D latch", "Register"):
        return i["D"]
    if k in ("JK FF", "SR FF"):
        a, b = (i["J"], i["K"]) if k == "JK FF" else (i["S"], i["R"])
        if a and b:
            return None if k == "SR FF" or q is None else 1 - q
        return 1 if a else 0 if b else q
    if q is None:
        return None
    if k == "T FF":
        return q ^ i["T"]
    if k == "Shift":
        return (q * 2 + i["D"]) % (1 << p.width)
    return (q + (-1 if k == "Up/down" and i["DOWN"] else 1)) % (
        p.modulus if k == "Mod-N" else 1 << p.width
    )


def explain(p):
    k = p.kind
    hints = {
        "Switch": "Click to invert the source bit.",
        "Button": "High only while pressed.",
        "Clock": "Square wave at the rate selected above. Step advances two half-cycles.",
        "Sensor": "Choose a mapped input from the active environment.",
        "Actuator": "Send a word to the selected physical channel on each rising edge.",
        "Register": "All D bits are captured together.",
        "Shift": "Shift toward the MSB and insert D into bit zero.",
        "Counter": "Increment modulo two raised to the word width.",
        "Up/down": "Count up when DOWN is low and down when it is high.",
        "Mod-N": "Count from zero to N minus one, then wrap.",
        "SR latch": "Set or reset while asserted. Both high is forbidden.",
        "D latch": "Transparent while enabled. Reset dominates.",
        "T FF": "Toggle on T. Hold when T is low.",
        "D FF": "Copy D into Q on the selected edge.",
        "JK FF": "J sets, K clears and both asserted toggle.",
        "SR FF": "S sets, R clears and both asserted produce X.",
        "Compare": "Unsigned comparison, with LT, EQ and GT flags.",
        "BCD7": "Decimal to abcdefg. Blank for inputs 10 through 15.",
        "Split": "Break a word into bits. B0 is least significant.",
        "Join": "Pack bits into a word. B0 is least significant.",
        "Traffic light": "Bits 2, 1 and 0 light red, yellow and green.",
        "Seven segment": "Active high abcdefg, with a in bit six.",
        "Probe": "Adds its input to the analyzer automatically.",
        "LED": "Illuminates on HIGH. Amber means unknown.",
        "Bus": "Set an unsigned word in binary.",
        "Display": "Shows the input word in binary.",
        "HIGH": "All bits driven high.",
        "LOW": "All bits driven low.",
    }
    if k in hints:
        return hints[k] + (
            " EN enables capture. Synchronous RST dominates."
            if memory(p) and not k.endswith("latch")
            else ""
        )
    for prefix, hint in [
        ("Mux", "Select D[S] and forward it to Y."),
        ("Demux", "Send A to output S. Other words are zero."),
        ("Decoder", "When enabled assert only output A."),
        ("Priority", "Encode the highest active bit. V means at least one bit is set."),
        ("Encoder", "One-hot input required. V indicates a valid code."),
    ]:
        if k.startswith(prefix):
            return hint
    if k.endswith("adder"):
        return "Add input bits. C is the high bit, Sum is the low bit."
    return {
        "AND": "Each bit is high only when both inputs are high.",
        "OR": "Each bit is high when either input is high.",
        "NOT": "Invert each input bit.",
        "XOR": "High for unequal bits.",
        "XNOR": "High for equal bits.",
        "NAND": "Invert the conjunction of corresponding bits.",
        "NOR": "High when both corresponding bits are low.",
    }[k]
