from gridline.circuit import Engine, Part
from gridline.examples import adder, decade
from gridline.scope import component_table, export, expressions, truth, waveform


def test_inspect():
    d = adder()
    assert truth(d).count("<tr>") == 9
    assert "XOR" in expressions(Engine(d))["U9.A"]
    assert component_table(Part("JK FF")).count("<tr>") == 33
    e = Engine(decade())
    for _ in range(10):
        e.step()
    assert "0000" in waveform(e)
    assert "U4.Q" in export(e)
    assert len(export(e).splitlines()) == 22
