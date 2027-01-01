"""Port definitions and word-level functions for the schematic library."""

KINDS = {
    "Sources": ["Switch", "Button", "HIGH", "LOW", "Bus", "Sensor"],
    "Logic": ["NOT"],
    "Outputs": ["LED", "Display", "Actuator", "Probe"],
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


def memory(p):
    return False


def ports(p):
    if p.kind in KINDS["Sources"]:
        return {}, {"Y": p.width}
    if p.kind in KINDS["Outputs"]:
        return {"A": p.width}, {}
    return {"A": p.width}, {"Y": p.width}


def compute(p, i, q, clock, sensors):
    k = p.kind
    mask = (1 << p.width) - 1
    if k in KINDS["Sources"]:
        return {"Y": {"Sensor": sensors.get(p.channel), "HIGH": mask, "LOW": 0}.get(k, p.value)}
    if k == "NOT" and i["A"] is not None:
        return {"Y": mask ^ i["A"]}
    return {}
