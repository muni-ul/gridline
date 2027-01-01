import json
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest

from gridline.controller import (
    LAMPS,
    REFERENCE,
    Inputs,
    compile_controller,
    decode,
    evaluate_controller,
    initial,
    reference,
    validate_controller,
)


def test_fixed_cycle():
    c = initial()
    states = []
    for tick in range(1, 28):
        states.append(str(c.phase))
        prev = c
        c = evaluate_controller(REFERENCE, c, Inputs(tick=tick), "fixed")
        assert c.q == prev.d
    assert "".join(states) == "5" + "0" * 10 + "112" + "3" * 10 + "445"


@pytest.mark.parametrize("phase", range(6))
def test_decode_and_minimum(phase):
    for ns, ew, n, e, clear in product((False, True), repeat=5):
        i = Inputs(int(ns), int(ew), ns, ew, n, e, clear, 1)
        c = decode(REFERENCE, phase, 0, i, "adaptive", "test")
        assert c.raw == c.lamps == LAMPS[phase] and "R" in c.lamps
        assert c.q == f"{phase:03b}"
        next_c = evaluate_controller(REFERENCE, c, i)
        assert next_c.q == c.d
        if phase % 3 != 2 or not clear:
            assert next_c.phase == phase


def test_priority_and_clearance():
    c = initial()
    for t in range(1, 12):
        c = evaluate_controller(
            REFERENCE, c, Inputs(tick=t, ew_emergency=t >= 4, clear=t not in (9, 10))
        )
        assert c.phase == int("00000011223"[t - 1])
        assert c.mealy == (4 <= t <= 8)
        assert c.moore == (7 <= t <= 8)


def test_capacity_hold_and_fault():
    c = initial()
    for t in range(1, 9):
        c = evaluate_controller(REFERENCE, c, Inputs(tick=t, clear=False))
        assert c.lamps == "RR"
        assert c.fault == (t == 8)


def test_competition_and_idle():
    for ew, duration in ((0, 30), (1, 12), (6, 6)):
        c = initial()
        for t in range(1, duration + 2):
            c = evaluate_controller(REFERENCE, c, Inputs(4, ew, True, ew > 0, tick=t))
            assert c.phase == int(bool(ew and t > duration))


@pytest.mark.parametrize("bad", ["illegal", "conflict", "occupied"])
def test_interlock(bad):
    c = evaluate_controller(REFERENCE, initial(), Inputs(tick=1, injection=bad))
    assert c.fault_tick == 1 and c.lamps == "RR"
    assert (c.raw == "GG") == (bad == "conflict")
    assert evaluate_controller(REFERENCE, c, Inputs(tick=2)) == c
    c = evaluate_controller(REFERENCE, c, Inputs(tick=3, injection="recover"))
    assert not c.fault and c.phase == 5 and not c.elapsed
    assert evaluate_controller(REFERENCE, c, Inputs(tick=4, clear=False)).phase == 5


def test_invalid_code():
    assert evaluate_controller(REFERENCE, replace(initial(), q="111"), Inputs()).fault


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(min=0),
        lambda d: d.update(max=5),
        lambda d: d.update(reset="S0"),
        lambda d: d["states"][0].update(id="S3"),
        lambda d: d["states"][2].update(bits="110"),
        lambda d: d["states"][2].update(bits="000"),
        lambda d: d["states"][0]["outputs"].update(ew="G"),
        lambda d: d["states"][1]["rules"][0].update(to="S3"),
        lambda d: d["states"][0].update(rules=[]),
        lambda d: d["states"][0]["rules"][0].update(when="getattr(x, 4)"),
        lambda d: d["states"][0]["rules"][0].update(when="true"),
        lambda d: d["states"][3]["rules"][0].update(to="S0"),
    ],
)
def test_rejected_definitions(change):
    d = reference()
    change(d)
    assert validate_controller(d)
    with pytest.raises(ValueError):
        compile_controller(d)
    c = evaluate_controller(d, initial(), Inputs())
    assert c.fault and c.lamps == "RR"


def test_applied_rule_order():
    d = json.loads(Path("docs/examples/controller.json").read_text())
    for duration in [8, 6]:
        p = compile_controller(d)
        c = initial(p)
        for t in range(duration + 1):
            c = evaluate_controller(p, c, Inputs(1, 1, True, True))
            assert c.phase == int(t == duration)
        d["states"][0]["rules"].reverse()
