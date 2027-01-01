"""Paired deterministic trials. Every arrival and route is shared across modes."""

import csv
import json
from dataclasses import asdict, dataclass
from hashlib import sha256
from io import StringIO

from .controller import compile_controller, reference
from .network import World, arrivals, reset, stats, step

SEEDS = (11, 22, 33, 44, 55)
SCENARIOS = ("mixed", "rush", "burst", "emergency")
DEFINITIONS = {
    "tick": "Simulated seconds since reset",
    "arrivals": "Scheduled vehicles including the initial population",
    "admitted": "Vehicles admitted to a lane by the horizon",
    "completed": "Trips reaching the destination by the horizon",
    "throughput": "Completed trips per simulated minute",
    "mean_wait": "Stopped seconds per completed trip, undefined if none",
    "total_wait": "Stopped seconds across all admitted vehicles",
    "completed_wait": "Stopped seconds across completed trips",
    "queued": "Stopped vehicles at the end of the tick",
    "mean_queue": "Mean of post-motion network queue samples, vehicles",
    "peak": "Peak network queue sample, vehicles",
    "unfinished": "Arrivals minus completions, including pending entries",
    "pending": "Unadmitted vehicles outside the network",
    "attempts": "Proposed conflicting greens blocked by the guard",
    "violations": "Effective lamp, occupancy, spacing or admission violations",
    "emergencies": "Ambulance ID and dispatch-to-exit seconds, null if censored",
}
PROTOCOL = {
    "version": 1,
    "warmup": 0,
    "drain": 0,
    "motion_ms": 100,
    "grid": [2, 2],
    "length": 22,
    "gap": 30,
    "car_speed": 56,
    "ambulance_speed": 66,
    "stop_offset": 38,
}


def encode(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, allow_nan=False)


def digest(value):
    return sha256(encode(value).encode()).hexdigest()[:16]


@dataclass
class Run:
    world: World
    series: list
    trace_hash: str

    @property
    def summary(self):
        return stats(self.world)


@dataclass
class Result:
    config: dict
    initial: list
    demand: list
    fixed: Run
    adaptive: Run

    def record(self):
        return {
            "config": self.config,
            "initial": self.initial,
            "demand": self.demand,
            **{
                r.world.mode: {"summary": r.summary, "series": r.series, "end": asdict(r.world)}
                for r in (self.fixed, self.adaptive)
            },
        }


def run_experiment(preset="mixed", seed=11, horizon=300, definition=None):
    if not 1 <= horizon <= 3600 or not 0 <= seed < 2**32:
        raise ValueError("Invalid experiment horizon or seed.")
    definition = reference() if definition is None else definition
    p = compile_controller(definition)
    trace = tuple(arrivals(preset, seed, t) for t in range(1, horizon + 1))
    initial = [asdict(car) for car in reset(preset, seed, "fixed", p).vehicles]
    demand = [asdict(e) for batch in trace for e in batch]
    identifier = digest([initial, demand])
    config = dict(
        preset=preset,
        seed=seed,
        horizon=horizon,
        trace_hash=identifier,
        controller_hash=digest(definition),
        controller=definition,
        **PROTOCOL,
    )

    def trial(mode):
        w = reset(preset, seed, mode, p)
        series = []
        for batch in trace:
            w, _ = step(w, batch, p, automatic=False)
            s = stats(w)
            series.append(
                {k: s[k] for k in ("tick", "queued", "total_wait", "mean_wait", "completed")}
            )
        return Run(w, series, identifier)

    return Result(config, initial, demand, trial("fixed"), trial("adaptive"))


def improvement(base, candidate, higher=False):
    if base in (None, 0) or candidate is None:
        return None
    return (candidate - base) * 100 / base * (1 if higher else -1)


def export_json(results):
    return encode({"definitions": DEFINITIONS, "results": [r.record() for r in results]})


def export_csv(results):
    f = StringIO(newline="")
    writer = csv.writer(f)
    writer.writerow(
        [
            "seed",
            "preset",
            "horizon",
            "trace_hash",
            "controller_hash",
            "mode",
            "record",
            "tick",
            "key",
            "value",
            "unit_or_definition",
        ]
    )
    for result in results:
        prefix = [
            result.config[k] for k in ("seed", "preset", "horizon", "trace_hash", "controller_hash")
        ]
        writer.writerow([*prefix, "both", "config", 0, "protocol", encode(result.config), "JSON"])
        for vehicle in result.initial:
            writer.writerow([*prefix, "both", "initial", 0, vehicle["id"], encode(vehicle), "JSON"])
        for e in result.demand:
            writer.writerow([*prefix, "both", "event", e["tick"], e["sequence"], encode(e), "JSON"])
        for run in (result.fixed, result.adaptive):
            w = run.world
            start = prefix + [w.mode]
            for k, v in run.summary.items():
                writer.writerow(
                    [
                        *start,
                        "summary",
                        w.tick,
                        k,
                        encode(v) if isinstance(v, list) else v,
                        DEFINITIONS[k],
                    ]
                )
            for sample in run.series:
                for k, v in sample.items():
                    if k != "tick":
                        writer.writerow([*start, "sample", sample["tick"], k, v, DEFINITIONS[k]])
            for key, records in asdict(w).items():
                for idx, row in enumerate(
                    records if isinstance(records, (list, tuple)) else [records]
                ):
                    writer.writerow([*start, "end", w.tick, f"{key}[{idx}]", encode(row), "JSON"])
    return f.getvalue()
