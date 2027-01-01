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
