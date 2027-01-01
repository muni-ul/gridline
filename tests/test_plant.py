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


def test_garage():
    from gridline.examples import garage

    p = Plant(Engine(garage()))
    for _ in range(10):
        p.trigger("Arrival")
    cycle(p, 12)
    assert p.machine.parked == 8 and p.machine.waiting == 2
    assert p.machine.segments == 127 and not p.machine.permit
    for _ in range(5):
        p.trigger("Departure")
    cycle(p, 9)
    assert p.machine.parked == 5 and p.machine.segments == 91


def test_lift():
    from gridline.examples import elevator

    p = Plant(Engine(elevator()))
    p.trigger("L2")
    p.trigger("L4")
    served = []
    for _ in range(12):
        cycle(p)
        m = p.machine
        if m.open:
            served.append(m.floor)
        assert not (m.open and m.floor != m.last)
    assert served == [3, 1] and not p.e.issues


def test_rail():
    from gridline.examples import railway

    p = Plant(Engine(railway()))
    cycle(p)
    p.trigger("Dispatch train")
    for _ in range(20):
        cycle(p)
        m = p.machine
        if 4 <= m.train <= 8:
            assert not m.car and m.gate == 2 and m.light
    assert m.passed == 2 and m.gate == 0
    p.e.design.wires.pop()
    p = Plant(Engine(p.e.design))
    p.trigger("Dispatch train")
    cycle(p, 8)
    assert p.machine.train == 3
