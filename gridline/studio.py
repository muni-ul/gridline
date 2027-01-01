"""Validated controller drafts, live read-only circuit, and local persistence."""

import json
import os
from copy import deepcopy
from functools import partial
from html import escape
from pathlib import Path

from nicegui import ui

from .controller import reference, validate_controller
from .hdl import archive
from .network import NODES
from .widgets import bits, button, el, html, icon, label, menu, node, popup

PRESET = Path(os.getenv("GRIDLINE_HOME", Path.home() / ".gridline")) / "controller.json"
LAMPS = {"R": "Red", "Y": "Yellow", "G": "Green"}


def save(draft, path=PRESET):
    if validate_controller(draft):
        raise ValueError("Cannot save an invalid controller.")
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix(".tmp")
    scratch.write_text(json.dumps(draft, indent=2), encoding="utf-8")
    scratch.replace(path)


def read(text):
    if len(text) > 64000:
        raise ValueError("Maximum controller size is 64 KB.")
    d = json.loads(text)
    errors = validate_controller(d)
    if errors:
        raise ValueError(errors[0][1])
    return d


def circuit(j):
    c, i = j.c, j.inputs
    return f"""<header><h2>{icon("circuit-board")}Live circuit <span class="tag">{label(j.id)}</span></h2><small>Rising edge · {i.tick} s</small></header>
    <div class="wire">
    <div><small>Next-state logic</small><b>D {bits(c.d)}</b></div>{icon("arrow-right")}
    <div><small>3 D flip-flops</small><b>Q {bits(c.q)}</b></div>{icon("arrow-right")}
    <div><small>Decode → guard</small><b>{c.raw[0]}/{c.raw[1]} → {c.lamps[0]}/{c.lamps[1]}</b></div>
    </div>
    <div class="feedback">Q feedback · elapsed {c.elapsed} s · NS {i.ns} / EW {i.ew} queued</div>
    <h3>Handoff indicator</h3><div class="comparison"><span>Moore · Q only <b class="{"G" if c.moore else ""}">{int(c.moore)}</b></span>
    <span>Mealy · Q + inputs <b class="{"G" if c.mealy else ""}">{int(c.mealy)}</b></span></div>
    <p>Moore signals a handoff during yellow. Mealy also reacts to an opposing ambulance sampled on green. Neither drives lamps. D assumes unchanged inputs at the next edge.</p>"""


class Studio:
    def __init__(self, dash):
        self.dash = dash
        self.draft = deepcopy(dash.s.definition)
        self.index = 0
        self.notice = ""
        self.draw()

    def draw(self):
        with el("studio", "main"):
            with el("view-heading"):
                html("FSM Studio", "", "h1")
                menu(
                    "Intersection",
                    {k: label(k) for k in range(len(NODES))},
                    self.dash.selected,
                    self.dash.select,
                )
                with el("actions"):
                    button(
                        "Reference",
                        lambda: self.replace(
                            reference(), "Reference restored in draft. Apply to run it."
                        ),
                    )
                    self.save_btn = button("Save", self.store, "save")
                    button("Load", self.load, "folder-open")
                    button("Import", self.upload, "upload")
                    self.export_btn = button("JSON", self.export, "download")
                    self.hdl_btn = button("HDL", self.hdl, "square-terminal")
                    self.apply_btn = button("Apply controller", self.apply, "check", "primary")
            self.status = html("", "studio-info").props("role=status")
            with el("studio-layout"):
                with el("panel diagram", "section"):
                    html(
                        f"<h2>{icon('git-fork')}State cycle</h2><small>Blue live · mint editing</small>",
                        "",
                        "header",
                    )
                    with el("diagram-body"):
                        with el("state-list"):
                            self.rows = [button("", partial(self.choose, k)) for k in range(6)]
                        self.nodes = {}
                        with el("cycle"):
                            for k in (0, 1, 2, 5, 4, 3):
                                with el(f"cell p{k}"):
                                    self.nodes[k] = button(
                                        "", partial(self.choose, k), classes="node"
                                    )
                                    html(icon("arrow-right"), "link", "span")
                self.properties = el("panel property", "section")
                self.live = html("", "panel circuit", "section")
            self.table = html("", "panel data-table", "section")
        self.form()
        self.dash.handlers.append(self.update)

    def choose(self, k):
        self.index = k
        self.form()

    def replace(self, d, message):
        self.draft = d
        self.notice = message
        self.choose(0)

    def store(self):
        try:
            if self.dash.hosted:
                self.dash.saves["controller"] = json.dumps(self.draft, allow_nan=False)
                self.notice = "Saved for this page. Download JSON before refreshing."
            else:
                save(self.draft)
                self.notice = "Saved on this computer in ~/.gridline/controller.json."
        except (OSError, ValueError):
            self.notice = "Unable to save. Check validation and local file permissions."
        self.update()

    def load(self):
        try:
            self.replace(
                read(
                    self.dash.saves.get("controller", "")
                    if self.dash.hosted
                    else PRESET.read_text(encoding="utf-8")
                ),
                "Loaded into the editor. Apply to run it.",
            )
        except (OSError, ValueError, RecursionError):
            self.notice = "No saved controller found. The active controller is unchanged."
            self.update()

    def upload(self):
        def form(dlg):
            async def imported(e):
                try:
                    self.replace(
                        read(await e.file.text()), "Imported into the draft. Apply to run it."
                    )
                except (ValueError, RecursionError) as error:
                    self.notice = f"Import rejected. {error}"
                    self.update()
                dlg.close()

            ui.upload(
                label="Choose controller JSON",
                auto_upload=True,
                max_file_size=64000,
                on_upload=imported,
                on_rejected=lambda: ui.notify("The maximum size is 64 KB."),
            ).props('accept=".json"')

        popup("Import controller", form)

    def hdl(self):
        ui.download.content(archive(self.draft), "gridline-hdl.zip", "application/zip")

    def export(self):
        if not validate_controller(self.draft):
            ui.download.content(
                json.dumps(self.draft, indent=2), "controller.json", "application/json"
            )

    def apply(self):
        if not validate_controller(self.draft):
            self.dash.running = False
            self.dash.auto_steps = 0
            self.dash.s.reset(definition=deepcopy(self.draft))
            self.notice = "Applied to all intersections. Reset to clearance."
            self.dash.refresh()

    def change(self, obj, key, value):
        if key == "id":
            old = obj[key]
            if self.draft["reset"] == old:
                self.draft["reset"] = value
            for phase in self.draft["states"]:
                for rule in phase["rules"]:
                    if rule["to"] == old:
                        rule["to"] = value
        obj[key] = value
        self.notice = ""
        self.update()

    def field(self, title, obj, key, integer=False, locked=False):
        def changed(e):
            v = e.value or ""
            if integer:
                v = int(v) if v.isascii() and v.isdigit() and len(v) < 5 else 0
            self.change(obj, key, v)

        box = ui.input(title, value=str(obj[key]), on_change=changed).props("outlined dense")
        if locked:
            box.props("readonly")
        if integer:
            box.props("inputmode=numeric maxlength=3")
        if key == "id":
            box.on("blur", self.form, args=[])

    def move(self, index, offset):
        rules = self.draft["states"][self.index]["rules"]
        item = rules.pop(index)
        if offset:
            rules.insert(index + offset, item)
        self.notice = ""
        self.form()

    def add(self):
        states = self.draft["states"]
        states[self.index]["rules"].append(
            dict(when="elapsed >= max", to=states[self.index + 1]["id"])
        )
        self.form()

    def form(self):
        self.properties.clear()
        idx = self.index
        states = self.draft["states"]
        state = states[idx]
        with self.properties:
            with el("", "header"):
                html("State properties", "", "h2")
                self.validity = html()
            with el("fields"):
                self.field("ID", state, "id")
                self.field("Phase name", state, "name")
                self.field("Bits", state, "bits")
                for axis in ("ns", "ew"):
                    with el():
                        ui.label(axis.upper() + " lamp")
                        menu(
                            axis.upper() + " lamp",
                            LAMPS,
                            state["outputs"][axis],
                            partial(self.change, state["outputs"], axis),
                        )
            self.errors = html("", "R feedback-error").props("role=alert")
            html(
                "<h3>Transition priority</h3><small>First match wins · otherwise hold</small>",
                "rule-heading",
            )
            rules = state["rules"]
            for k, rule in enumerate(rules):
                with el("rule"):
                    html(str(k + 1), "", "b")
                    self.field(f"Condition {k + 1}", rule, "when", locked=bool(idx % 3))
                    if idx % 3 == 0:
                        keys = [state["id"], states[idx + 1]["id"]]
                        menu(
                            f"Destination {k + 1}",
                            {v: v or "?" for v in keys} | {rule["to"]: rule["to"] or "?"},
                            rule["to"],
                            partial(self.change, rule, "to"),
                        )
                        for shift, symbol, title in (
                            (-1, "arrow-up", "Move earlier"),
                            (1, "arrow-down", "Move later"),
                            (0, "trash-2", "Delete rule"),
                        ):
                            b = button("", partial(self.move, k, shift), symbol, "icon", title)
                            if not 0 <= k + shift < len(rules) or len(rules) == 1:
                                b.props("disabled")
                    else:
                        ui.label("→ " + rule["to"])
            if idx % 3 == 0:
                with el("rule-heading"):
                    if len(rules) < 8:
                        button("Add rule", self.add, "plus", "text-btn")
                    button("Condition syntax", self.syntax, "book-open", "text-btn")
            else:
                html("<p>Clearance edges are locked. Adjust their duration below.</p>")
            html("Timing and reset <small>seconds</small>", "", "h3")
            with el("timers"):
                for key, title in (
                    ("min", "Min green"),
                    ("max", "Max green"),
                    ("fixed", "Fixed green"),
                    ("yellow", "Yellow"),
                    ("red", "All red"),
                ):
                    self.field(title, self.draft, key, True)
                with el():
                    ui.label("Reset")
                    ids = [states[k]["id"] for k in (2, 5)] + [self.draft["reset"]]
                    menu(
                        "Reset phase",
                        {v: v or "?" for v in ids},
                        self.draft["reset"],
                        partial(self.change, self.draft, "reset"),
                    )
            html(
                "<p>Adaptive greens follow the ordered rules. Fixed mode uses the fixed timer. Both respect priority and clearance. The last applied definition stays live while you edit.</p>"
            )
        self.update()

    def syntax(self):
        popup(
            "Conditions and priority",
            """<p>Combine demand, emergency or clear with !, &amp;&amp;, || and parentheses. Compare current, opposing, elapsed, min or max with integers 0–999.</p><p>Try <code>demand &amp;&amp; opposing &gt;= 3</code>. Target the same phase to hold it, or its yellow successor to yield. Rules run from top to bottom.</p><p>Minimum green, emergency priority, no-demand hold and the competing-demand maximum take priority over your rules.</p>""",
        )

    def update(self):
        j = self.dash.s.world.junctions[self.dash.selected]
        live = -1 if j.c.fault else j.c.phase
        self.live.content = circuit(j)
        errors = validate_controller(self.draft)
        self.validity.content = (
            f'<span class="R">{len(errors)} validation errors</span>'
            if errors
            else '<span class="G">Valid definition</span>'
        )
        self.errors.content = "<br>".join(escape(msg) for k, msg in errors if k in (-1, self.index))
        self.errors.visible = bool(self.errors.content)
        self.status.content = escape(
            self.notice
            or ("Unapplied edits. " if self.draft != self.dash.s.definition else "")
            + "Apply resets the network, clock and measurements."
        )
        for btn in (self.save_btn, self.apply_btn, self.export_btn, self.hdl_btn):
            if errors:
                btn.props("disabled")
            else:
                btn.props(remove="disabled")
        states = self.draft["states"]
        table = []
        for k, n in enumerate(states):
            sid = escape(n["id"])
            code = escape(n["bits"])
            self.rows[k].content = f"<b>{sid}</b><span>{code}</span>"
            self.rows[k].props(f'aria-pressed="{str(k == self.index).lower()}"')
            self.nodes[k].content = node(n["id"], n["name"])
            self.nodes[k].classes(remove="active editing")
            if k == live:
                self.nodes[k].classes("active")
            if k == self.index:
                self.nodes[k].classes("editing")
            conditions = "<br>".join(
                f"{r + 1}. {escape(rule['when'])}" for r, rule in enumerate(n["rules"])
            )
            conditions += "".join(
                f'<div class="R">{escape(msg)}</div>' for pos, msg in errors if pos == k
            )
            targets = "<br>".join(
                escape(rule["to"])
                + " · "
                + escape(next((s["bits"] for s in states if s["id"] == rule["to"]), "?"))
                for rule in n["rules"]
            )
            table.append(
                f'<tr class="{"current" if k == live else ""}"><td>{sid}</td><td>{escape(n["name"])}</td><td>{code}</td><td>{n["outputs"]["ns"]} / {n["outputs"]["ew"]}</td><td>{targets}</td><td>{conditions}</td></tr>'
            )
        self.table.content = f"""<header><h2>State table</h2><small>Draft · live phase marked in blue</small></header>
        <div class="table-wrap"><table><thead><tr><th>State</th><th>Phase</th><th>Q</th><th>NS / EW</th><th>Next · D</th><th>Ordered conditions</th></tr></thead><tbody>{"".join(table)}</tbody></table></div>"""
