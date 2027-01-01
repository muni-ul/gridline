"""Reproduce all reference comparisons from the terminal."""

import argparse
from pathlib import Path

from .experiment import SCENARIOS, SEEDS, export_csv, export_json, run_experiment


def report(results):
    lines = [
        "# Reference experiments",
        "",
        "Each row is a 300-second paired replay with the default controller settings. Both sides use the same starting vehicles and ordered arrival trace. No warm-up or drain period is included. Values are fixed → adaptive. Wait is the mean stopped time for completed trips. Total wait includes all admitted vehicles. Unfinished includes vehicles waiting to enter.",
        "",
        "| Scenario | Seed | Trace ID | Completed | Mean wait (s) | Total wait (s) | Unfinished | Pending | Violations |",
        "| --- | ---: | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in results:
        a, b = r.fixed.summary, r.adaptive.summary
        values = [r.config["preset"], str(r.config["seed"]), r.config["trace_hash"]]
        for key in ("completed", "mean_wait", "total_wait", "unfinished", "pending", "violations"):
            fmt = ".2f" if key == "mean_wait" else ".1f" if key == "total_wait" else "d"
            values.append(f"{a[key]:{fmt}} → {b[key]:{fmt}}")
        lines.append("| " + " | ".join(values) + " |")
    lines += [
        "",
        "Reproduce with `python -m gridline.benchmark`. Full JSON and CSV include the controller definition, end states, measured time series, arrivals and metric definitions.",
    ]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("gridline-results"))
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    results = [run_experiment(preset, seed) for preset in SCENARIOS for seed in SEEDS]
    for name, data in [
        ("benchmarks.md", report(results)),
        ("benchmarks.csv", export_csv(results)),
        ("benchmarks.json", export_json(results)),
    ]:
        (args.output / name).write_text(data, encoding="utf-8", newline="")
    print(f"Wrote {len(results)} pairs to {args.output}")


if __name__ == "__main__":
    main()
