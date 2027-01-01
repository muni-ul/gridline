import pytest

from gridline.circuit import Design, Engine


def test_round_trip_and_unknown():
    d = Design()
    a = d.add("Switch")
    b = d.add("NOT")
    assert Engine(d).values[b + ".Y"] is None
    d.link(a + ".Y", b + ".A")
    d.probes.append(b + ".Y")
    assert Design.load(d.dump()) == d
    e = Engine(d)
    assert e.values[b + ".Y"] == 1
    d.nodes[a].value = 1
    assert e.settle()[b + ".Y"] == 0
    d.link(a + ".Y", b + ".A")
    assert "multiple drivers" in Engine(d).errors[0]
    assert Engine(d).values[b + ".Y"] is None


def test_graph_errors():
    d = Design()
    d.add("NOT", width=2)
    d.add("NOT", width=2)
    d.link("U2.Y", "U1.A")
    d.link("U1.Y", "U2.A")
    e = Engine(d)
    assert "loop" in e.errors[0] and e.values["U2.Y"] is None
    d.nodes["U2"].width = 1
    assert "width" in Engine(d).errors[0]
    d.nodes["U2"].width = -1
    assert "configuration" in Engine(d).errors[0]
    with pytest.raises(ValueError):
        Design.load(d.dump())


def test_large_reverse_chain():
    d = Design()
    for n in range(120):
        d.add("NOT")
        d.link(f"U{n + 2}.Y", f"U{n + 1}.A")
    d.add("HIGH")
    assert Engine(d).values["U1.Y"] == 1
