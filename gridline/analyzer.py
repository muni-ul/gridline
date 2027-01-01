"""Edge-sampled logic recorder. Imported traces are inspection-only."""

import csv
from functools import partial
from io import StringIO

from nicegui import ui

from .network import NODES
from .widgets import button, clock, el, html, icon, label, menu, popup, wave

REGISTERS = ("Q2", "Q1", "Q0", "D2", "D1", "D0")
SENSORS = ("NS_SENSOR", "EW_SENSOR", "NS_EMERG", "EW_EMERG", "ZONE_CLEAR")
LAMPS = ("NS_G", "NS_Y", "NS_R", "EW_G", "EW_Y", "EW_R")
FLAGS = ("ALL_RED", "FAULT", "MOORE", "MEALY")
RAW = tuple("RAW_" + k for k in LAMPS)
BITS = ("CLK", *REGISTERS, *SENSORS, *LAMPS, *FLAGS, *RAW)
COLUMNS = ("junction", "tick", "elapsed", "ns_queue", "ew_queue", *BITS)
GROUPS = {
    "logic": "Register & lamps",
    "inputs": "Inputs & priority",
    "safety": "Raw & effective",
    "all": "All signals",
}
VISIBLE = {
    "logic": ("CLK", *REGISTERS, "NS_G", "NS_Y", "EW_G", "EW_Y", "ALL_RED", "FAULT"),
    "inputs": ("CLK", *SENSORS, "MOORE", "MEALY", "NS_G", "EW_G", "FAULT"),
    "safety": ("CLK", *RAW, *LAMPS, "ZONE_CLEAR", "ALL_RED", "FAULT"),
    "all": BITS,
}


def sample(tick, j):
    i, c = j.inputs, j.c
    fields = [
        j.id + 1,
        tick,
        c.elapsed,
        i.ns,
        i.ew,
        1,
        *c.q,
        *c.d,
        i.ns_sensor,
        i.ew_sensor,
        i.ns_emergency,
        i.ew_emergency,
        i.clear,
    ]

    def lamps(pair):
        return [value == color for value in pair for color in "GYR"]

    fields.extend([*lamps(c.lamps), c.lamps == "RR", c.fault, c.moore, c.mealy, *lamps(c.raw)])
    return dict(zip(COLUMNS, map(int, fields), strict=True))


def export_trace(rows):
    f = StringIO(newline="")
    writer = csv.DictWriter(f, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()


def import_trace(text):
    reader = csv.reader(StringIO(text.lstrip("\ufeff")), strict=True)
    if next(reader, None) != list(COLUMNS):
        raise ValueError("Choose a Gridline trace CSV with the original column names.")
    rows = []
    for n, values in enumerate(reader, 2):
        if (
            len(rows) >= 600
            or len(values) != len(COLUMNS)
            or any(not v.isdecimal() or len(v) > 10 for v in values)
        ):
            raise ValueError(f"Invalid sample at row {n}. Limit 600 samples.")
        row = dict(zip(COLUMNS, map(int, values), strict=True))
        if rows and (
            row["tick"] != rows[-1]["tick"] + 1 or row["junction"] != rows[-1]["junction"]
        ):
            raise ValueError("Samples must be consecutive and from one junction.")
        if (
            not 1 <= row["junction"] <= len(NODES)
            or any(row[k] > 1 for k in BITS)
            or row["CLK"] != 1
        ):
            raise ValueError(f"Invalid ID or bit at row {n}.")
        for prefix in ("NS_", "EW_", "RAW_NS_", "RAW_EW_"):
            if sum(row[prefix + k] for k in "RYG") != 1:
                raise ValueError(f"Invalid lamp encoding at row {n}.")
        if (
            row["ALL_RED"] != row["NS_R"] * row["EW_R"]
            or (row["FAULT"] and not row["ALL_RED"])
            or not (row["NS_R"] or row["EW_R"])
        ):
            raise ValueError(f"Inconsistent guard output at row {n}.")
        rows.append(row)
    if not rows:
        raise ValueError("Trace contains no samples.")
    return rows


def color(key):
    if key.endswith("_G"):
        return "#4be5b0"
    if key.endswith("_Y") or "EMERG" in key:
        return "#ffbe60"
    if key.endswith("_R") or key in ("ALL_RED", "FAULT"):
        return "#ff7d86"
    return "#bfa0ff" if key.startswith("D") else "#7cb8ff"


class Analyzer:
    def __init__(self, dash):
        self.dash = dash
        self.frozen = None
        self.cursor = None
        self.group = "logic"
        self.width = 24
        self.drawing = False
        with el("analyzer", "main"):
            with el("view-heading"):
                html("Logic Analyzer", "", "h1")
                self.junction = menu(
                    "Intersection",
                    {k: label(k) for k in range(len(NODES))},
                    dash.selected,
                    self.choose,
                )
                with el("actions"):
                    button(
                        "Circuit signals",
                        lambda: dash.show("Logic Analyzer", True),
                        "circuit-board",
                    )
                    menu("Channels", GROUPS, self.group, partial(self.option, "group"))
                    menu(
                        "Time window",
                        {n: f"{n} s" for n in (12, 24, 48, 96)},
                        24,
                        partial(self.option, "width"),
                    )
                    button("Import CSV", self.upload, "upload")
                    button("Export CSV", self.download, "download")
            with el("panel recorder", "section"):
                with el("", "header"):
                    self.source = html("", "", "h2")
                    self.follow = button("Follow live", self.live, "activity")
                self.detail = html("", "readout")
                self.plot = html("", "analyzer-plot")
                with el("scrub"):
                    button(
                        "",
                        partial(self.shift, -1),
                        "arrow-right",
                        "icon backward",
                        "Previous sample",
                    )
                    self.slider = ui.slider(min=0, max=1, value=1, on_change=self.scrub).props(
                        'aria-label="Trace cursor" color=blue'
                    )
                    button("", partial(self.shift, 1), "arrow-right", "icon", "Next sample")
            html(
                "<p>Move the cursor to inspect an edge. The clock marks one cycle per second. Inputs are sampled before Q changes. D predicts the next edge if those inputs hold. Imported samples never drive traffic.</p>"
            )
        dash.handlers.append(self.update)

    def option(self, field, value):
        setattr(self, field, value)
        self.update()

    def live(self):
        self.frozen = self.cursor = None
        self.junction(self.dash.selected)
        self.update()

    def choose(self, index):
        self.frozen = self.cursor = None
        self.dash.select(index)

    def rows(self):
        return self.frozen or [sample(t, js[self.dash.selected]) for t, js in self.dash.s.trace]

    def download(self):
        ui.download.content(export_trace(self.rows()), "gridline-trace.csv", "text/csv")

    def upload(self):
        def body(dlg):
            async def uploaded(event):
                try:
                    self.frozen = import_trace(await event.file.text())
                    self.cursor = self.frozen[-1]["tick"]
                    self.junction(self.frozen[0]["junction"] - 1)
                    self.update()
                except (ValueError, csv.Error) as err:
                    ui.notify(str(err), type="negative")
                dlg.close()

            ui.upload(
                label="Trace CSV · up to 600 samples",
                auto_upload=True,
                max_file_size=200000,
                on_upload=uploaded,
                on_rejected=lambda: ui.notify("File too large"),
            ).props('accept=".csv"')

        popup("Import logic samples", body)

    def shift(self, delta):
        self.cursor = int(self.slider.value) + delta
        self.update()

    def scrub(self, event):
        if not self.drawing:
            self.cursor = int(event.value)
            self.update()

    def update(self):
        trace = self.dash.s.trace
        if self.frozen:
            first, last = self.frozen[0]["tick"], self.frozen[-1]["tick"]
        else:
            first, last = trace[0][0], trace[-1][0]
        if self.cursor is not None:
            self.cursor = max(first, min(last, self.cursor))
        pos = last if self.cursor is None else self.cursor
        self.drawing = True
        self.slider.min = 0
        self.slider.max = max(last, 1)
        self.slider.min = first
        self.slider.value = pos
        self.drawing = False
        n = self.width
        end = min(last, max(first + n - 1, pos + n // 2))
        start = max(first, end - n + 1)
        rows = (
            self.frozen[start - first : end - first + 1]
            if self.frozen
            else [sample(t, js[self.dash.selected]) for t, js in trace if start <= t <= end]
        )
        row = rows[pos - start]
        title = (
            "Imported · read only"
            if self.frozen
            else "Live samples"
            if self.cursor is None
            else "Inspecting history"
        )
        self.source.content = (
            icon("activity") + title + f' <span class="tag">{label(row["junction"] - 1)}</span>'
        )
        self.follow.content = icon("activity") + (
            "Return to live" if self.frozen else "Follow live"
        )
        self.detail.content = "".join(
            f"<span>{key}<b>{value}</b></span>"
            for key, value in (
                ("Tick", clock(pos)),
                ("Q", "".join(str(row[k]) for k in REGISTERS[:3])),
                ("D", "".join(str(row[k]) for k in REGISTERS[3:])),
                ("Elapsed", str(row["elapsed"]) + " s"),
                ("NS queue", row["ns_queue"]),
                ("EW queue", row["ew_queue"]),
            )
        )
        data = []
        for key in VISIBLE[self.group]:
            data.append(
                wave(key, [r[key] for r in rows], n, color(key)).replace(
                    "</span>", f'</span><b style="color:{color(key)}">{row[key]}</b>', 1
                )
            )
        loc = 100 * (n - 1 - (end - pos) + 0.5) / n
        ticks = "".join(
            f"<span>{t if t >= first else ''}</span>" for t in range(end - n, end + 1, n // 6)
        )
        self.plot.content = f'<div class="axis">{ticks}</div><div class="wave-grid">{"".join(data)}<div class="cursor-space"><div style="left:{loc:.3f}%"></div></div></div>'
