"""NiceGUI schematic editor. Only this module handles pointer coordinates."""

import os
from copy import deepcopy
from functools import partial
from html import escape
from pathlib import Path

from nicegui import ui

from . import environment
from .challenge_panel import Coach
from .circuit import Design, Engine, word
from .examples import EXAMPLES, adder
from .parts import KINDS, explain, memory, ports
from .plant import MAPS, Plant
from .schematic import color, draw, glyph, height, pins, route
from .scope import component_table, truth, waveform
from .widgets import button, el, html, icon, menu, popup

FILE = Path(os.getenv("GRIDLINE_HOME", Path.home() / ".gridline")) / "circuit.json"


def bar(name):
    return el("lab-row " + name)


class Desk:
    def __init__(self, dash):
        self.dash = dash
        self.coach = Coach(self)
        self.show_scene = True
        self.d = adder()
        self.engine = Engine(self.d)
        self.plant = Plant(self.engine)
        self.past, self.future = [], []
        self.selected = {"U4"}
        self.preview = None
        self.wire = self.source = self.drag = None
        self.changed = set()
        self.width, self.height = 900, 490
        self.snap = True
        self.drag_kind = None
        self.fit()
        self.running = False

    def show(self):
        with el("lab", "main"):
            with bar("lab-tools"):
                self.controls()
                button("", partial(self.undo, False), "rotate-ccw", "icon", "Undo")
                button("", partial(self.undo, True), "rotate-ccw", "icon redo", "Redo")
                self.example_label = menu(
                    "Examples",
                    {"Examples": "Examples", **{k: k for k in EXAMPLES}},
                    "Examples",
                    self.example,
                    "workflow",
                )
                button("Save", self.save, "save")
                button("Load", self.load, "folder-open")
                button("Import", self.upload, "upload")
                button(
                    "Export",
                    lambda: ui.download.content(self.d.dump(), "circuit.json", "application/json"),
                    "download",
                )
                button("Clear", lambda: self.replace(Design()), "trash-2", "text-btn")
                self.env_menu = menu(
                    "Environment",
                    {s: s for s in MAPS},
                    self.d.scene,
                    self.choose_scene,
                    "building-2",
                )
                self.split_btn = button("Split view", self.split, "expand")
                self.extra()
            self.coach.area = bar("challenge")
            self.coach.draw()
            with el("lab-grid") as self.grid:
                with el("panel library"):
                    html(icon("circuit-board") + "Components", "", "h2")
                    ui.input(
                        placeholder="Search components", on_change=lambda e: self.catalog(e.value)
                    ).props('dense outlined clearable aria-label="Search components"')
                    self.shelf = el("shelf")
                    self.catalog("")
                with el("panel drawing"):
                    with el("", "header"):
                        self.title = html("", "", "h2")
                        with bar("zoom"):
                            self.snap_btn = button("Snap", self.toggle_snap, "scan", "text-btn")
                            button("", partial(self.scale, 0.8), "minus", "icon", "Zoom out")
                            self.factor = button("", self.center, title="Fit circuit")
                            button("", partial(self.scale, 1.25), "plus", "icon", "Zoom in")
                    with el("sheet").props('tabindex="0" aria-label="Circuit canvas"') as sheet:
                        self.sheet = sheet
                        ui.element("q-resize-observer").on("resize", self.resize)
                        self.svg = html("", "schematic")
                        fields = ["offsetX", "offsetY", "ctrlKey", "shiftKey", "button", "buttons"]
                        sheet.on("pointerdown", self.down, args=fields)
                        sheet.on("pointermove", self.move, args=fields, throttle=0.035)
                        sheet.on("pointerup", self.up, args=fields)
                        sheet.on("pointerleave", self.leave, args=[])
                        sheet.on("dragover.prevent", lambda: None, args=[], throttle=0.25)
                        sheet.on("drop.prevent", self.drop, args=fields)
                        sheet.on(
                            "wheel.prevent",
                            lambda e: self.scale(1.12 if e.args["deltaY"] < 0 else 1 / 1.12),
                            args=["deltaY"],
                            throttle=0.08,
                        )
                    self.status = html("", "lab-status")
                self.right = el("panel attributes")
                environment.setup(self)
                with el("panel lab-bottom"):
                    with bar("scope-tools"):
                        html(icon("activity") + "Logic analyzer", "", "h2")
                        button(
                            "Truth table",
                            lambda: popup("Circuit truth table", truth(self.d)),
                            "list-tree",
                            "text-btn",
                        )
                        button(
                            "Inspect signals",
                            lambda: self.dash.show("Logic Analyzer", True),
                            "expand",
                            "text-btn",
                        )
                    self.trace = html("", "scope")
            ui.keyboard(on_key=self.key, ignore=["input", "textarea", "select"])
            self.inspect()
            self.render()

    def controls(self):
        self.run_btn = button("Run", self.toggle, "play", "primary")
        button("Step", self.step, "skip-forward")
        button("", self.rebuild, "rotate-ccw", "icon", "Reset circuit")
        self.rate = menu(
            "Clock rate", {n: f"{n} Hz" for n in (0.25, 0.5, 1, 2, 4, 8, 10)}, 1, self.speed
        )
        self.time = html("", "cycle-time")
        self.rate(self.d.hz)

    def speed(self, hz):
        self.d.hz = hz
        self.elapsed = 0

    def pause(self):
        self.running = False
        self.run_btn.content = icon("play") + "Run"

    def toggle(self):
        if self.running:
            self.pause()
        else:
            self.elapsed = 0
            self.running = True
            self.run_btn.content = icon("pause") + "Pause"

    def pulse(self, ns):
        if not self.running:
            return
        self.elapsed += ns * self.d.hz * 2
        count = int(self.elapsed // 1e9)
        if count:
            self.elapsed %= 1e9
            self.advance(min(count, 20))

    def step(self):
        self.pause()
        self.advance(2)

    def advance(self, count):
        prev = self.engine.values
        for _ in range(count):
            self.plant.advance()
        self.changed = {k for k, v in self.engine.values.items() if v != prev.get(k)}
        self.render()

    def choose_scene(self, name):
        self.remember()
        self.d.scene = name
        self.show_scene = name != "Bench"
        self.rebuild()

    def split(self):
        self.show_scene = not self.show_scene
        environment.layout(self)
        self.render()

    def trigger(self, key):
        self.plant.trigger(key)
        self.render()
        ui.notify(key + " queued", timeout=900)

    def extra(self):
        button("Challenges", self.coach.choose, "cpu", "challenge-btn")
        button("Guide", self.guide, "circle-question-mark", "text-btn")

    def guide(self):
        popup(
            "Circuit Studio",
            "<p>Drag a part from the library or click to add. Click a switch to toggle. Press and hold a Button. Connect an output circle to an input circle. Select a wire to remove it.</p><p>Drag empty space to pan. Scroll to zoom. Shift-click for multiple selection. Use R to rotate, D to duplicate, Delete to remove, Z and Y to undo and redo. Escape cancels wiring. Click the zoom percentage to fit.</p><p>Mint means high, slate means low and amber X marks an unknown signal. Save stores one design. For online sessions, export before refreshing. Export creates a portable JSON file.</p>",
        )

    def catalog(self, query):
        self.shelf.clear()
        with self.shelf:
            for group in ("Sources", "Logic", "Routing", "Arithmetic", "Sequential", "Outputs"):
                names = KINDS[group]
                found = [k for k in names if (query or "").lower() in (group + " " + k).lower()]
                if not found:
                    continue
                html(group, "lab-label")
                for k in found:
                    b = button(k, partial(self.add, k), "", "part")
                    badge = (
                        f'<svg viewBox="-34 -25 68 50" stroke="currentColor" fill="none">{glyph(k)}</svg>'
                        if group == "Logic"
                        else icon(
                            {
                                "Sources": "radio",
                                "Outputs": "activity",
                                "Routing": "git-fork",
                                "Arithmetic": "plus",
                            }.get(group, "cpu")
                        )
                    )
                    b.content = badge + escape(k)
                    b.props('draggable="true"').on("dragstart", partial(self.pick, k), args=[])

    def pick(self, kind):
        self.drag_kind = kind

    def drop(self, e):
        if self.drag_kind:
            self.add(self.drag_kind, self.point(e))
            self.drag_kind = None

    def point(self, e):
        return (
            (e.args["offsetX"] - self.dx) / self.zoom,
            (e.args["offsetY"] - self.dy) / self.zoom,
        )

    def resize(self, e):
        if e.args["width"] > 0:
            self.width, self.height = e.args["width"], e.args["height"]
            self.center()

    def fit(self):
        nodes = list(self.d.nodes.values())
        if not nodes:
            self.zoom, self.dx, self.dy = 1, self.width / 2, self.height / 2
            return
        left = min(p.x - (height(p) / 2 if p.turn % 2 else 64) for p in nodes) - 26
        r = max(p.x + (height(p) / 2 if p.turn % 2 else 64) for p in nodes) + 26
        t = min(p.y - (64 if p.turn % 2 else height(p) / 2) for p in nodes) - 50
        b = max(p.y + (64 if p.turn % 2 else height(p) / 2) for p in nodes) + 40
        self.zoom = min(1.35, self.width / (r - left), self.height / (b - t))
        self.dx = (self.width - (r + left) * self.zoom) / 2
        self.dy = (self.height - (b + t) * self.zoom) / 2

    def center(self):
        self.fit()
        self.paint()

    def scale(self, factor):
        z = max(0.12, min(3, self.zoom * factor))
        self.dx = self.width / 2 + (self.dx - self.width / 2) * z / self.zoom
        self.dy = self.height / 2 + (self.dy - self.height / 2) * z / self.zoom
        self.zoom = z
        self.paint()

    def toggle_snap(self):
        self.snap = not self.snap
        self.paint()

    def coord(self, v):
        step = 20 if self.snap else 1
        return max(-100000, min(100000, round(v / step) * step))

    def paint(self):
        self.snap_btn.props(f'aria-pressed="{str(self.snap).lower()}"')
        self.factor.content = f"{self.zoom:.0%}"
        size = max(6, 20 * self.zoom)
        self.sheet.style(
            f"background-position:{self.dx - size / 2}px {self.dy - size / 2}px;background-size:{size}px {size}px"
        )
        self.svg.content = draw(self)

    def render(self):
        self.paint()
        e = self.engine
        widths = e.ins | e.outs
        self.time.content = f"Cycle {e.cycle} · CLK {e.level}"
        self.time.props('aria-label="Circuit clock"')
        self.prediction.content = "".join(
            f"Q {word(e.state[k], self.d.nodes[k].width)} → {word(e.next[k], self.d.nodes[k].width)} next"
            for k in self.selected
            if k in e.next
        )
        self.title.content = (
            f"{icon('workflow')}{len(self.d.nodes)} parts · {len(self.d.wires)} wires"
        )
        msg = (
            escape(e.issues[0])
            if e.issues
            else "Circuit valid"
            if self.d.nodes
            else "Drag a part here to begin"
        )
        if self.source:
            msg = f"{self.source} → choose an input"
        self.status.content = f'<span style="color:{color(None if e.issues else 1)}">{msg}</span><span>● HIGH　<span style="color:#91add2">● LOW</span>　<span style="color:#ffbe63">● X</span></span>'
        self.readout.content = "".join(
            f'<div>{pin}<b style="color:{color(v)}">{word(v, widths[pin])}</b></div>'
            for pin, v in e.values.items()
            if pin.split(".")[0] in self.selected
        )
        self.issues.content = "<br>".join(escape(t) for t in e.issues[:12])
        environment.update(self)
        self.bottom()
        self.changed.clear()

    def bottom(self):
        self.trace.content = waveform(self.engine)

    def remember(self, before=None):
        self.past = (self.past + [before or deepcopy(self.d)])[-60:]
        self.future.clear()

    def undo(self, redo=False):
        a, b = (self.future, self.past) if redo else (self.past, self.future)
        if a:
            b.append(deepcopy(self.d))
            self.replace(a.pop(), False)

    def replace(self, d, record=True):
        if record:
            self.remember()
        self.d = d
        self.example_label("Examples")
        self.show_scene = True
        self.selected = set()
        self.fit()
        self.rebuild()

    def rebuild(self):
        self.coach.invalidate()
        self.pause()
        if self.d.hz in (0.25, 0.5, 1, 2, 4, 8, 10):
            self.rate(self.d.hz)
        self.preview = None
        self.wire = self.source = self.drag = None
        self.engine = Engine(self.d)
        self.plant = Plant(self.engine)
        environment.layout(self)
        self.inspect()
        self.render()

    def example(self, name):
        if name in EXAMPLES:
            self.replace(EXAMPLES[name]())
            self.example_label(name)

    def add(self, kind, point=None):
        if len(self.d.nodes) >= 160:
            return ui.notify("Component limit reached")
        self.remember()
        x, y = point or (
            (self.width / 2 - self.dx) / self.zoom,
            (self.height / 2 - self.dy) / self.zoom,
        )
        if not point:
            while any(abs(x - p.x) < 125 and abs(y - p.y) < 90 for p in self.d.nodes.values()):
                x += 160
        w = (
            4
            if kind in ("Bus", "Join", "Split", "Register", "Shift", "Counter", "Mod-N", "Up/down")
            else 1
        )
        key = self.d.add(kind, self.coord(x), self.coord(y), width=w)
        self.selected = {key}
        if not point:
            self.fit()
        self.rebuild()

    def remove(self):
        if self.wire is None and not self.selected:
            return
        self.remember()
        if self.wire is not None:
            self.d.wires.pop(self.wire)
        else:
            for k in self.selected:
                del self.d.nodes[k]
            self.d.wires = [
                w for w in self.d.wires if not any(p.split(".")[0] in self.selected for p in w)
            ]
            self.d.probes = [pin for pin in self.d.probes if pin.split(".")[0] not in self.selected]
        self.selected = set()
        self.rebuild()

    def duplicate(self):
        if not self.selected or len(self.d.nodes) + len(self.selected) > 160:
            return
        self.remember()
        keys = {}
        for k in sorted(self.selected):
            p = deepcopy(self.d.nodes[k])
            new = self.d.add(p.kind)
            keys[k] = new
            p.x, p.y = self.coord(p.x + 40), self.coord(p.y + 100)
            self.d.nodes[new] = p
        for a, b in self.d.wires[:]:
            u, v = a.split(".")
            j, terminal = b.split(".")
            if u in keys and j in keys and len(self.d.wires) < 1024:
                self.d.link(keys[u] + "." + v, keys[j] + "." + terminal)
        self.selected = set(keys.values())
        self.fit()
        self.rebuild()

    def rotate(self):
        if self.selected:
            self.remember()
            for k in self.selected:
                p = self.d.nodes[k]
                p.turn = (p.turn + 1) % 4
            self.paint()

    def down(self, e):
        x, y = self.point(e)
        self.drag = None
        self.wire = None
        multi = e.args.get("shiftKey") or e.args.get("ctrlKey")
        xy = pins(self.d)
        for pin, (a, b) in reversed(xy.items()):
            if (x - a) ** 2 + (y - b) ** 2 <= max(10, min(13, 9 / self.zoom)) ** 2:
                if pin in self.engine.outs:
                    self.source = pin if self.source != pin else None
                elif self.source:
                    if len(self.d.wires) >= 1024:
                        return
                    self.remember()
                    self.d.link(self.source, pin)
                    self.rebuild()
                else:
                    self.wire = next((n for n, w in enumerate(self.d.wires) if w[1] == pin), None)
                    self.selected = set()
                self.inspect()
                self.render()
                return
        self.source = None
        for k, p in reversed(self.d.nodes.items()):
            a, b = abs(x - p.x), abs(y - p.y)
            if p.turn % 2:
                a, b = b, a
            if a <= 55 and b <= height(p) / 2:
                if multi:
                    self.selected.symmetric_difference_update({k})
                elif k not in self.selected:
                    self.selected = {k}
                self.drag = (k, x, y, deepcopy(self.d), False, multi)
                if p.kind == "Button" and not multi:
                    self.input(p, 1)
                self.inspect()
                self.render()
                return
        self.selected = set()
        for n, (u, v) in enumerate(self.d.wires):
            if u not in xy or v not in xy:
                continue
            line = route(xy[u], xy[v])
            if any(
                min(a, c) - 6 <= x <= max(a, c) + 6 and min(b, d) - 6 <= y <= max(b, d) + 6
                for (a, b), (c, d) in zip(line, line[1:], strict=False)
            ):
                self.wire = n
                break
        if self.wire is None:
            self.drag = (
                None,
                e.args["offsetX"],
                e.args["offsetY"],
                (self.dx, self.dy),
                False,
                False,
            )
        self.inspect()
        self.render()

    def move(self, e):
        if self.source and e.args.get("buttons"):
            self.preview = self.point(e)
            self.paint()
            return
        if not self.drag:
            return
        k, x, y, old, moved, multi = self.drag
        if k is None:
            self.dx = old[0] + e.args["offsetX"] - x
            self.dy = old[1] + e.args["offsetY"] - y
        else:
            a, b = self.point(e)
            if abs(a - x) + abs(b - y) < 4 and not moved:
                return
            if not moved:
                self.remember(old)
            self.drag = k, x, y, old, True, multi
            for key in self.selected:
                p, q = self.d.nodes[key], old.nodes[key]
                p.x, p.y = self.coord(q.x + a - x), self.coord(q.y + b - y)
        self.paint()

    def up(self, e):
        if self.source:
            self.preview = None
            x, y = self.point(e)
            for pin, (a, b) in pins(self.d).items():
                if (
                    pin in self.engine.ins
                    and (x - a) ** 2 + (y - b) ** 2 <= 144
                    and len(self.d.wires) < 1024
                ):
                    self.remember()
                    self.d.link(self.source, pin)
                    self.rebuild()
                    return
            self.paint()
        if not self.drag:
            return
        self.move(e)
        k, _, _, _, moved, multi = self.drag
        if k and not moved and not multi and self.d.nodes[k].kind == "Switch":
            self.flip(k)
        self.leave()

    def leave(self):
        if self.preview:
            self.preview = None
            self.paint()
        self.drag = None
        for p in self.d.nodes.values():
            if p.kind == "Button" and p.value:
                self.input(p, 0)

    def flip(self, k):
        p = self.d.nodes[k]
        self.remember()
        self.input(p, 1 - p.value)

    def input(self, p, v):
        p.value = v
        prev = self.engine.values
        self.engine.settle()
        self.changed = {k for k, v in self.engine.values.items() if v != prev.get(k)}
        self.render()

    def property(self, k, field, value):
        p = self.d.nodes[k]
        if field == "label" and not value.isprintable():
            return ui.notify("Use printable characters")
        if getattr(p, field) == value:
            return
        self.remember()
        setattr(p, field, value)
        if field == "label":
            self.coach.invalidate()
            self.render()
            return
        if field == "width":
            p.value %= 1 << p.width
            valid = pins(self.d)
            self.d.wires = [w for w in self.d.wires if all(t in valid for t in w)]
            self.d.probes = [t for t in self.d.probes if t in valid]
            if p.kind == "Mod-N":
                p.modulus = min(p.modulus, 1 << p.width)
        self.rebuild()

    def inspect(self):
        self.right.clear()
        with self.right:
            html(icon("sliders-horizontal") + "Inspector", "", "h2")
            if self.wire is not None:
                a, b = self.d.wires[self.wire]
                html(f"{a} → {b}", "lab-info")
                self.probe(a)
                button("Delete wire", self.remove, "trash-2")
            elif self.selected:
                with bar("edit-tools"):
                    button("", self.rotate, "rotate-ccw", "icon redo", "Rotate")
                    button("Duplicate", self.duplicate, "plus")
                    button("", self.remove, "trash-2", "icon", "Delete")
                if len(self.selected) == 1:
                    k = next(iter(self.selected))
                    p = self.d.nodes[k]
                    html(f"{k} · {escape(p.kind)}", "lab-label")
                    html(explain(p), "lab-info component-hint")
                    name = ui.input("Label", value=p.label).props("dense outlined maxlength=32")
                    name.on(
                        "change",
                        lambda: self.property(k, "label", (name.value or "")[:32]),
                        args=[],
                    )
                    if p.kind == "Switch":
                        button("Toggle input", partial(self.flip, k), "radio")
                    if p.kind == "Bus":
                        field = ui.input("Binary word", value=word(p.value, p.width)).props(
                            "dense outlined maxlength=16"
                        )

                        def change():
                            val = field.value
                            if not val or set(val) - set("01") or len(val) > p.width:
                                return ui.notify("Use up to one bit per bus line")
                            self.remember()
                            self.input(p, int(val, 2))

                        button("Set word", change)
                    if p.kind not in (
                        "D FF",
                        "T FF",
                        "SR FF",
                        "JK FF",
                        "D latch",
                        "SR latch",
                        "Clock",
                        "LED",
                        "Traffic light",
                        "Seven segment",
                        "Switch",
                        "Button",
                        "Full adder",
                        "Half adder",
                        "BCD7",
                    ) and not p.kind.startswith(("Decoder", "Encoder", "Priority")):
                        menu(
                            "Word width",
                            {i: f"{i} bit" for i in range(1, 17)},
                            p.width,
                            partial(self.property, k, "width"),
                        )
                    self.properties(k, p)
                else:
                    html(f"{len(self.selected)} selected", "lab-info")
            else:
                html(
                    "Select a component to edit it. Connect an output circle to an input circle.",
                    "lab-info",
                )
            self.prediction = html("", "prediction")
            self.readout = html("", "pin-list")
            self.issues = html("", "lab-info warnings")

    def probe(self, pin):
        def toggle_probe():
            if pin in self.d.probes:
                self.d.probes.remove(pin)
            elif len(self.d.probes) < 32:
                self.d.probes.append(pin)
            else:
                return ui.notify("Up to 32 probes")
            self.inspect()
            self.render()

        button(("Unpin " if pin in self.d.probes else "Probe ") + pin, toggle_probe, "activity")

    def properties(self, k, p):
        environment.mapping(self, k, p)
        button(
            "State table" if memory(p) else "Pin table",
            lambda: popup(
                p.kind + " · " + ("Active transition" if memory(p) else "Function"),
                component_table(p),
            ),
            "book-open",
        )
        if memory(p) and not p.kind.endswith("latch"):
            menu(
                "Trigger",
                {"rise": "Rising edge", "fall": "Falling edge"},
                p.edge,
                partial(self.property, k, "edge"),
            )
        if p.kind == "Mod-N":
            n = ui.number("Modulus", value=p.modulus, min=2, max=1 << p.width, precision=0).props(
                "dense outlined"
            )
            button(
                "Set modulus",
                lambda: self.property(k, "modulus", max(2, min(1 << p.width, int(n.value or 2)))),
            )
        for pin in ports(p)[1] or ports(p)[0]:
            self.probe(k + "." + pin)

    def key(self, e):
        if not e.action.keydown or self.dash.page != "Circuit Studio":
            return
        k = e.key.name.lower()
        if k == "escape":
            self.preview = None
            self.source = self.wire = None
            self.selected = set()
            self.inspect()
            self.render()
        if k in ("backspace", "delete"):
            self.remove()
        if k == "r":
            self.rotate()
        if k == "d":
            self.duplicate()
        if k in ("z", "y"):
            self.undo(k == "y" or e.modifiers.shift)

    def save(self):
        try:
            if self.dash.hosted:
                self.dash.saves["circuit"] = self.d.dump()
                ui.notify("Circuit saved for this page. Export before refreshing.")
                return
            FILE.parent.mkdir(exist_ok=True, parents=True)
            FILE.write_text(self.d.dump(), encoding="utf8")
            ui.notify("Circuit saved")
        except OSError:
            ui.notify("Unable to save circuit")

    def load(self):
        try:
            self.replace(
                Design.load(
                    self.dash.saves.get("circuit", "")
                    if self.dash.hosted
                    else FILE.read_text(encoding="utf8")
                )
            )
        except (ValueError, OSError):
            ui.notify("No valid saved circuit")

    def upload(self):
        def body(dlg):
            async def receive(e):
                try:
                    self.replace(Design.load(await e.file.text()))
                    dlg.close()
                except ValueError:
                    ui.notify("Invalid circuit file")

            ui.upload(auto_upload=True, max_file_size=256000, on_upload=receive)

        popup("Import circuit", body)
