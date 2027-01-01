from xml.etree.ElementTree import fromstring

import pytest

from gridline.city import district, traffic
from gridline.controller import reference
from gridline.session import Clock, Session
from gridline.studio import read, save


def test_fractional_clock():
    for fps, speed in ((24, 0.5), (60, 1), (144, 2), (30, 4)):
        clock = Clock()
        frames = int(fps * 48 / speed)
        count = sum(
            clock.elapse((n + 1) * 10**9 // fps - n * 10**9 // fps, speed) for n in range(frames)
        )
        assert count == 48 and clock.remainder == 0


def test_demo_and_exact_replay():
    s = Session()
    s.reset(demo=True)
    for _ in range(125):
        s.advance()
    assert any(js[0].c.phase % 3 == 1 for t, js in s.trace if 30 <= t < 45)
    assert len(s.world.metrics.emergencies) == 1 and s.world.metrics.emergencies[0][2]
    assert not s.world.metrics.violations
    before = s.world, s.trace, s.log
    s.replay()
    for _ in range(125):
        s.advance()
    assert (s.world, s.trace, s.log) == before


def test_bounded_history():
    s = Session(900)
    assert len(s.trace) == 600 and len(s.log) == 150
    assert s.trace[-1] == (900, s.world.junctions)


def test_artwork_and_motion_are_data_driven():
    s = Session(29)
    fromstring(district())
    moving = fromstring(traffic(s.world, 0, 0.5))
    animations = moving.findall(".//{*}g[@style]")
    assert len(animations) == sum(v.path[0] != v.pos for v in s.world.vehicles + s.world.exited)
    assert all(a.attrib["style"].count("--p") == 11 for a in animations)
    assert "animation:drive" not in traffic(s.world)
    assert "linear -0.1250s both" in traffic(s.world, 1, 0.5, 0.25)


def test_save_load_roundtrip(tmp_path):
    d = reference()
    path = tmp_path / "controller.json"
    save(d, path)
    d["states"][1]["outputs"]["ew"] = "G"
    with pytest.raises(ValueError):
        save(d, path)
    assert read(path.read_text()) == reference()
    with pytest.raises(ValueError):
        read('{"states": []}')
