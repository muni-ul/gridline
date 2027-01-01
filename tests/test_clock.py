from itertools import product

from gridline.circuit import Design, Engine, Part
from gridline.examples import decade
from gridline.parts import successor


def test_decade():
    e = Engine(decade())
    assert not e.issues
    for n in range(30):
        assert e.state["U4"] == n % 10
        e.step()
    assert e.cycle == 30
    assert len(e.history) == 61


def test_parallel_and_falling():
    d = Design()
    for kind in ("Clock", "HIGH", "LOW", "D FF", "D FF", "D FF"):
        d.add(kind)
    for n in (4, 5, 6):
        for pin, src in [
            ("CLK", "U1.Y"),
            ("EN", "U2.Y"),
            ("RST", "U3.Y"),
            ("D", "U2.Y" if n == 4 else "U4.Q"),
        ]:
            d.link(src, f"U{n}.{pin}")
    d.nodes["U6"].edge = "fall"
    e = Engine(d)
    e.half()
    assert e.state == {"U4": 1, "U5": 0, "U6": 0}
    e.half()
    assert e.state["U6"] == 1
    e.step()
    assert e.state["U5"] == 1


def test_transitions():
    for q, a, b in product(range(2), repeat=3):
        i = {"EN": 1, "RST": 0}
        assert successor(Part("JK FF"), dict(i, J=a, K=b), q) == (1 - b if q else a)
        for k in ("SR FF", "SR latch"):
            assert successor(Part(k), dict(i, S=a, R=b), q) == (
                None if a and b else a or (q and not b)
            )
        assert successor(Part("T FF"), dict(i, T=a), q) == q ^ a
        assert successor(Part("D latch"), dict(i, D=a, EN=b), q) == (a if b else q)
        assert successor(Part("Shift", width=2), dict(i, D=a), q) == q * 2 + a
    assert successor(Part("Register", width=4), dict(i, D=15), 0) == 15
    assert successor(Part("Counter", width=4), i, 15) == 0
    assert successor(Part("Up/down", width=3), dict(i, DOWN=1), 0) == 7
