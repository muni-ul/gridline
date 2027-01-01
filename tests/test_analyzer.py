import pytest

from gridline.analyzer import export_trace, import_trace, sample
from gridline.session import Session


def test_trace_round_trip_and_guard():
    s = Session(30)
    s.schedule("fault", 0, "conflict")
    s.advance()
    rows = [sample(t, js[0]) for t, js in s.trace]
    assert import_trace(export_trace(rows)) == rows
    r = rows[-1]
    assert r["RAW_NS_G"] == r["RAW_EW_G"] == r["ALL_RED"] == r["FAULT"] == 1
    assert r["NS_G"] == r["EW_G"] == 0
    for key, val in (("junction", 4), ("tick", 333), ("NS_G", 1), ("FAULT", 2)):
        with pytest.raises(ValueError):
            import_trace(export_trace(rows[:-1] + [{**r, key: val}]))
