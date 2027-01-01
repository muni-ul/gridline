"""Port definitions and word-level functions for the schematic library."""

KINDS = {
    "Sources": ["Switch", "Button", "HIGH", "LOW", "Bus", "Sensor"],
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
        or not 2 <= p.modulus <= 65536
    ):
        raise ValueError
    if any(
        not isinstance(v, str) or len(v) > 32 or not v.isprintable() for v in (p.label, p.channel)
    ):
        raise ValueError


SEGMENTS = (126, 48, 109, 121, 51, 91, 95, 112, 127, 123, 119, 31, 78, 61, 79, 71)


def memory(p):
    return False


def ports(p):
    k, w = p.kind, p.width
    out = {"Y": w}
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
