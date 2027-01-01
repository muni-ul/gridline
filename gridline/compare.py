"""Compare controller behavior on a single shared, immutable arrival schedule."""

import asyncio
from functools import partial

from nicegui import run, ui

from .city import traffic
from .experiment import (
    DEFINITIONS,
    SCENARIOS,
    SEEDS,
    digest,
    export_csv,
    export_json,
    improvement,
    run_experiment,
)
from .network import PRESETS
from .widgets import button, el, html, icon, menu, popup

# Keep long benchmark batches from competing with the simulation loop.
BENCHMARK_SLOT = asyncio.Semaphore(1)

MEASURES = {
    "completed": "Completed trips",
    "throughput": "Throughput · trips/min",
    "mean_wait": "Mean wait · s",
    "total_wait": "All waiting · s",
    "mean_queue": "Mean queue · vehicles",
    "peak": "Peak queue · vehicles",
    "queued": "Queue at end",
    "unfinished": "Unfinished trips",
    "pending": "Pending outside",
    "completed_wait": "Completed wait · s",
    "arrivals": "Arrivals",
    "admitted": "Admitted",
    "emergencies": "Ambulance time · s",
    "attempts": "Conflict attempts",
    "violations": "Violations",
}
PLOTS = {
    "queued": "Network queue · vehicles",
    "mean_wait": "Mean completed wait · s",
    "completed": "Completed trips",
    "total_wait": "All waiting · s",
}


def value(v):
    if v is None:
        return "—"
    if isinstance(v, list):
        return ", ".join(str(t) if t is not None else "Censored" for _, t in v) or "—"
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def chart(pair, key):
    data = [[s[key] for s in r.series] for r in (pair.fixed, pair.adaptive)]
    high = max(1, max((v for vs in data for v in vs if v is not None), default=0))
    lines = []
    for vs, color in zip(data, ("#6eaaff", "#4ae2b1"), strict=True):
        pts = " ".join(
            f"{800 * i / max(1, len(vs) - 1):.2f},{145 - 140 * v / high:.2f}"
            for i, v in enumerate(vs)
            if v is not None
        )
        if pts:
            lines.append(
                f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="1.7" vector-effect="non-scaling-stroke"/>'
            )
    if not lines:
        return "<p>No completed trips in this run.</p>"
    return f'<div class="plot-top"><small>{value(high)}</small><span>Fixed {value(data[0][-1])}</span><span>Adaptive {value(data[1][-1])}</span></div><svg viewBox="0 0 800 150" preserveAspectRatio="none" aria-label="{PLOTS[key]}">{"".join(lines)}</svg><div class="plot-base"><small>1 s</small><small>{len(data[0])} s</small></div>'


def table(pair):
    a, b = pair.fixed.summary, pair.adaptive.summary
    lines = []
    for k, name in MEASURES.items():
        pct = (
            None
            if k in ("admitted", "arrivals", "emergencies", "completed_wait")
            else improvement(a[k], b[k], k in ("completed", "throughput"))
        )
        color = "G" if pct and pct > 0 else "R" if pct else ""
        change = "—" if pct is None else f"{pct:+.1f}%"
        lines.append(
            f'<tr><td title="{DEFINITIONS[k]}">{name}</td><td>{value(a[k])}</td><td>{value(b[k])}</td><td class="{color}">{change}</td></tr>'
        )
    return f'<div class="table-wrap"><table><thead><tr><th>Network metric</th><th>Fixed</th><th>Adaptive</th><th>Gain</th></tr></thead><tbody>{"".join(lines)}</tbody></table></div>'


class Compare:
    def __init__(self, dash):
        self.dash = dash
        self.preset = dash.s.preset if dash.s.preset in SCENARIOS else "mixed"
        self.seed = 11
        self.duration = 300
        self.results = []
        self.plot_key = "queued"
        with el("reports", "main"):
            with el("view-heading"):
                html("Compare", "", "h1")
                with el("actions"):
                    menu(
                        "Demand",
                        {v: PRESETS[v] for v in SCENARIOS},
                        self.preset,
                        partial(setattr, self, "preset"),
                    )
                    menu(
                        "Seed",
                        {**{v: f"Seed {v}" for v in SEEDS}, 0: "All 5 seeds"},
                        self.seed,
                        partial(setattr, self, "seed"),
                    )
                    menu(
                        "Horizon",
                        {v: f"{v} s" for v in (60, 120, 300, 600)},
                        self.duration,
                        partial(setattr, self, "duration"),
                    )
                    self.run = button("Run comparison", self.compute, "play", "primary")
                    self.csv = button("CSV", partial(self.download, "csv"), "download")
                    self.json = button("JSON", partial(self.download, "json"), "download")
            self.message = html("", "report-status").props("role=status")
            self.tabs = el("actions result-tabs")
            self.result = el()
        ui.timer(0.05, self.compute, once=True)

    def download(self, kind):
        if self.results:
            content = export_csv(self.results) if kind == "csv" else export_json(self.results)
            ui.download.content(
                content,
                "gridline-report." + kind,
                "text/csv" if kind == "csv" else "application/json",
            )

    async def compute(self):
        for b in (self.run, self.csv, self.json):
            b.props("disabled")
        self.result.clear()
        self.tabs.clear()
        self.results = []
        seeds = SEEDS if self.seed == 0 else (self.seed,)
        preset, horizon, d = self.preset, self.duration, self.dash.s.definition
        try:
            for k, seed in enumerate(seeds, 1):
                self.message.content = f"Running pair {k} of {len(seeds)} · {PRESETS[preset]} · seed {seed} · {horizon} s"
                async with BENCHMARK_SLOT:
                    if self.result.is_deleted:
                        return
                    trial = await run.io_bound(run_experiment, preset, seed, horizon, d)
                if self.result.is_deleted or trial is None:
                    return
                self.results.append(trial)
            self.message.content = f"{len(seeds)} paired run{'s' if len(seeds) > 1 else ''} · Same arrivals, roads and starting vehicles · No warm-up or drain · Separate from the city clock"
            if len(seeds) > 1:
                with self.tabs:
                    for k, seed in enumerate(seeds):
                        button(f"Seed {seed}", partial(self.report, k))
            self.report(0)
            for b in (self.csv, self.json):
                b.props(remove="disabled")
        except (ValueError, RuntimeError):
            if not self.result.is_deleted:
                self.message.content = (
                    "Unable to complete this experiment. Check the controller and run again."
                )
            raise
        finally:
            if not self.run.is_deleted:
                self.run.props(remove="disabled")

    def report(self, k):
        pair = self.results[k]
        self.result.clear()
        for i, b in enumerate(self.tabs):
            b.props(f'aria-pressed="{str(k == i).lower()}"')
        cfg = pair.config
        d = cfg["controller"]

        def plot(key):
            self.plot_key = key
            graph.content = chart(pair, key)

        with self.result:
            with el("report-layout"):
                with el("report-left"):
                    with el("pair-maps"):
                        for title, trial in (
                            ("Fixed timer", pair.fixed),
                            ("Adaptive", pair.adaptive),
                        ):
                            with el("panel", "section"):
                                html(
                                    f"<h2>{title}</h2><small>{cfg['horizon']} s</small>",
                                    "",
                                    "header",
                                )
                                with el("mini"):
                                    html(traffic(trial.world, None, inline=False), "mini-scene")
                                html(
                                    f"<b>{trial.summary['completed']} completed</b> · {trial.summary['unfinished']} unfinished",
                                    "map-foot",
                                )
                    with el("panel plot-panel", "section"):
                        with el("", "header"):
                            html(icon("chart-line") + "History", "", "h2")
                            menu("History metric", PLOTS, self.plot_key, plot)
                        graph = html(chart(pair, self.plot_key), "history-plot")
                    html(
                        f"""<h3>{PRESETS[cfg["preset"]]} · Seed {cfg["seed"]} · {cfg["horizon"]} s</h3>
                    <p>Fixed {d["fixed"]} s · Adaptive {d["min"]}–{d["max"]} s under competing demand · Yellow {d["yellow"]} s · All red ≥ {d["red"]} s</p>
                    <small>Trace {cfg["trace_hash"]} · Controller {digest(d)}</small>""",
                        "panel protocol",
                    )
                with el("panel data-table comparison-table", "section"):
                    with el("", "header"):
                        html("Results", "", "h2")
                        button("Definitions", self.explain, "book-open", "text-btn")
                    html(table(pair))
                    html(
                        "<p>Gain measures change from fixed to adaptive. Positive values favor adaptive. A zero baseline has no percentage. Mean wait includes completed trips only.</p>"
                    )

    def explain(self):
        text = "<p>For completions and throughput, gain = (adaptive − fixed) / fixed × 100%. Reverse the subtraction for lower-is-better measures. Read outstanding demand alongside the mean wait.</p>"
        popup(
            "Metric definitions",
            text
            + "".join(
                f"<p><strong>{name}</strong> · {DEFINITIONS[k]}</p>" for k, name in MEASURES.items()
            ),
        )
