from gridline.circuit import Engine
from gridline.examples import intersection, priority
from gridline.plant import Plant


def cycle(plant, n=1):
    for _ in range(n):
        plant.advance()
        plant.advance()


def test_road():
    plant = Plant(Engine(intersection()))
    lamps = []
    for _ in range(60):
        cycle(plant)
        lamps.append(plant.world.junctions[0].c.lamps)
    assert "GR" in lamps and "RG" in lamps
    assert "GG" not in lamps and plant.world.metrics.completed
    for i, lamp in enumerate(lamps):
        if i and lamp in ("GR", "RG") and lamps[i - 1] != lamp:
            assert lamps[i - 3 : i] == (["RY", "RY", "RR"] if lamp == "GR" else ["YR", "YR", "RR"])


def test_interlock():
    d = intersection()
    d.wires[-1] = ("U6.LT", d.wires[-1][1])
    p = Plant(Engine(d))
    cycle(p, 20)
    c = p.world.junctions[0].c
    assert c.fault and c.lamps == "RR" and c.raw == "GG"
    d.wires.pop()
    p = Plant(Engine(d))
    cycle(p)
    assert p.world.junctions[0].c.fault


def test_dispatch():
    p = Plant(Engine(priority()))
    p.trigger("Amb W")
    cycle(p)
    assert p.commands()["Priority EW"] == 1
    cycle(p, 90)
    assert p.world.metrics.emergencies[0][-1]
    assert p.commands()["Priority EW"] == 0
