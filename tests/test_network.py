from copy import deepcopy
from dataclasses import replace

import pytest

from gridline.network import GAP, Car, Event, Metrics, lane, reset, stats, step


def test_replay_and_immutability():
    a = b = reset("emergency")
    for _ in range(80):
        before = a
        saved = deepcopy(a)
        a, _ = step(a)
        b, _ = step(b)
        assert saved != a and saved == before and a == b
    assert not any(j.requests for j in a.junctions)
    assert a.metrics.emergencies[0][2]


@pytest.mark.parametrize("mode", ["fixed", "adaptive"])
@pytest.mark.parametrize("preset", ["rush", "stress"])
def test_seeded_replay_safety(mode, preset):
    w = reset(preset, 22, mode)
    if preset == "stress":
        assert len(w.vehicles) == w.metrics.queued == 100
    for tick in range(1, 601):
        w, _ = step(w, [Event(tick, "arrival", 0, "W", 32)] if tick % 150 == 0 else [])
        m = w.metrics
        assert m.arrivals == m.admitted + sum(b.count for b in w.pending)
        assert m.admitted == m.completed + len(w.vehicles)
        for frame in range(1, 11):
            front = {}
            occupied = {}
            for v in sorted(w.vehicles + w.exited, key=lambda car: -car.pos):
                pos, old = v.path[frame], v.path[frame - 1]
                assert 0 <= pos - old <= 6.601
                assert front.get(v.route, 1e5) - pos >= GAP - 1e-8
                front[v.route] = pos
                for g in v.route.gates:
                    if g.line < pos <= g.release:
                        if old <= g.line:
                            assert w.junctions[g.id].c.lamps[v.route.axis] == "G"
                        assert occupied.setdefault(g.id, v.route.axis) == v.route.axis
        assert not m.violations and not any(j.c.fault for j in w.junctions)
    assert m.completed and m.peak
    if preset == "rush":
        assert m.arrivals > m.admitted


def test_manual_wait():
    w = reset("empty")
    assert stats(w)["mean_wait"] is None
    w = replace(w, vehicles=(Car(1, lane("W", 0), 0, pos=682, speed=0),), metrics=Metrics(1, 1))
    for _ in range(30):
        w, _ = step(w)
    s = stats(w)
    assert s["completed"] == 1 and s["peak"] == 1 and s["throughput"] == 2
    assert s["mean_wait"] == s["total_wait"] == 9 and s["mean_queue"] == 9 / 30


def test_fault_spillback():
    w = reset("empty")
    events = [Event(1, "arrival", 0, "W", 40), Event(1, "fault", 1, "conflict")]
    for _ in range(80):
        w, _ = step(w, events)
    assert w.junctions[1].c.fault and w.metrics.attempts == 1
    assert w.pending and not w.metrics.completed
    assert not any(242 < v.pos <= 340 or v.pos > 682 for v in w.vehicles)


def test_requests():
    w = reset("empty")
    w, _ = step(w, [Event(1, "ambulance", 0, "W"), Event(1, "detector", 1, "on")])
    assert [j.requests for j in w.junctions[:2]] == [((1, "W"),)] * 2
    assert w.junctions[1].inputs.ns_sensor and not w.junctions[1].inputs.ns
    for _ in range(15):
        w, _ = step(w)
    assert not w.junctions[0].requests and w.junctions[1].requests
    w, _ = step(w, [Event(17, "cancel", 0, "1")])
    assert not w.junctions[1].requests and w.vehicles[0].ambulance


@pytest.mark.parametrize(
    "scenario,mode,completed,wait,pending",
    [
        ("mixed", "fixed", 250, 3159.2, 0),
        ("mixed", "adaptive", 256, 2753.4, 0),
        ("rush", "fixed", 338, 6898.3, 19),
        ("rush", "adaptive", 324, 7744.6, 33),
    ],
)
def test_pre_migration_parity(scenario, mode, completed, wait, pending):
    w = reset(scenario, 11, mode)
    for _ in range(300):
        w, _ = step(w)
    s = stats(w)
    assert (s["completed"], s["completed_wait"], s["pending"]) == (completed, wait, pending)
