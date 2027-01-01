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


def test_all_components_with_unknown_inputs():
    from gridline.parts import KINDS, explain
    from gridline.scope import component_table

    for kind in sum(KINDS.values(), []):
        d = Design()
        k = d.add(kind, width=4 if kind == "Mod-N" else 1)
        e = Engine(Design.load(d.dump()))
        e.step()
        assert explain(d.nodes[k]) and component_table(d.nodes[k])
        if e.ins:
            assert e.errors


def test_broken_import():
    for data in [
        "null",
        "[]",
        '{"nodes":{"U1":{"kind":"Switch","value":5}}}',
        '{"hz":3}',
        '{"nodes":{"U1":{"kind":"NOT"}},"probes":["U1.Ghost"]}',
    ]:
        with pytest.raises(ValueError):
            Design.load(data)
