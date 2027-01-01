import csv
import io
import json

import pytest

from gridline.experiment import (
    DEFINITIONS,
    SEEDS,
    export_csv,
    export_json,
    improvement,
    run_experiment,
)


@pytest.mark.parametrize("seed", SEEDS)
def test_same_trace(seed):
    r = run_experiment("rush", seed, 90)
    assert r.fixed.trace_hash == r.adaptive.trace_hash == r.config["trace_hash"]
    assert r.fixed.summary["arrivals"] == r.adaptive.summary["arrivals"]
    assert not r.fixed.summary["violations"] and not r.adaptive.summary["violations"]
    assert len(r.fixed.series) == len(r.adaptive.series) == 90
    assert r.fixed.world.tick == r.adaptive.world.tick == 90


def test_fairness():
    assert improvement(100, 120) == -20
    assert improvement(100, 120, True) == 20
    assert improvement(0, 0) is None and improvement(None, 4) is None
    assert run_experiment("emergency", 11, 8).adaptive.summary["emergencies"][0][1] is None
    assert run_experiment("empty", 11, 20).fixed.summary["mean_wait"] is None


def test_export():
    pair = run_experiment("burst", 22, 45)
    data = export_json([pair])
    assert data == export_json([run_experiment("burst", 22, 45)])
    assert set(json.loads(data)["results"][0]["fixed"]["summary"]) == set(DEFINITIONS)
    rows = list(csv.DictReader(io.StringIO(export_csv([pair]))))
    assert all(r["trace_hash"] == pair.fixed.trace_hash and None not in r for r in rows)
    assert {r["mode"] for r in rows} == {"both", "fixed", "adaptive"}
    assert len([r for r in rows if r["record"] == "sample"]) == 2 * 45 * 4
