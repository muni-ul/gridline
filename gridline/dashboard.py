"""One isolated simulation and clock for each local browser connection."""

from functools import partial
from time import perf_counter_ns

from nicegui import ui

from .analyzer import Analyzer
from .city import project, sprites, traffic
from .compare import Compare
from .controller import reference
from .desk import Desk
from .network import DIRECTIONS, NODES, PRESETS, stats
from .scope import inspect_trace
from .session import CHAPTERS, Session, chapter
from .studio import Studio
from .widgets import (
    button,
    clock,
    el,
    entries,
    html,
    icon,
    inspector,
    label,
    menu,
    popup,
    preview,
    stats_bar,
)

MODES = {"adaptive": "Adaptive", "fixed": "Fixed timer"}
VIEWS = {
    "City": "building-2",
    "Circuit Studio": "circuit-board",
    "FSM Studio": "git-fork",
    "Logic Analyzer": "activity",
    "Compare": "git-compare-arrows",
}


class Dashboard:
    def __init__(self, *, hosted=False):
        self.hosted = hosted
        self.saves = {}
        self.s = Session(28)
        self.selected = 0
        self.direction = "W"
        self.speed = 1
        self.running = True
        self.zoom = 1.0
        self.offset = (0.0, 0.0)
        self.auto_steps = 0
        self.tour_pause = False
        self.handlers = []
        self.nav = {}
        self.speeds = {}
        self.client = ui.context.client
        self.last_activity = perf_counter_ns()
        with el("app") as shell:
            if hosted:
                for event in ("pointerdown", "keydown", "wheel"):
                    shell.on(event, self.touch, args=[], throttle=1)
            html(
                f'<svg xmlns="http://www.w3.org/2000/svg" style="position:absolute;width:0;height:0" aria-hidden="true">{sprites()}</svg>'
            )
            with el("mast"):
                html(
                    '<img alt="" width="32" height="32" src="/assets/gridline.svg">Gridline',
                    "brand",
                )
                with el("", "nav").props('aria-label="Workspace"'):
                    for page, symbol in VIEWS.items():
                        self.nav[page] = button(page, partial(self.show, page), symbol)
                with el("tools"):
                    self.tour = button("Guided demo", self.demo, "circle-play", "tour")
                    button("", self.help, "circle-question-mark", "icon help", "Quick guide")
            self.desk = Desk(self)
            with el("toolbar") as self.toolbar:
                with el("playback"):
                    self.run_button = button("", self.toggle, classes="primary run")
                    button(
                        "Step", self.single, "skip-forward", title="Pause and advance one second"
                    )
                    button("Reset", self.reset, "rotate-ccw")
                with el("segmented").props('role=group aria-label="Playback speed"'):
                    for speed in (0.5, 1, 2, 4):
                        self.speeds[speed] = button(f"{speed}×", partial(self.set_speed, speed))
                self.time = html("", "clock")
                button("", self.replay, "workflow", "icon replay", "Replay session")
                with el("scenario"):
                    html("Scenario", "", "span")
                    self.preset = menu("Scenario", PRESETS, "mixed", self.scenario, "list-filter")
            self.notice = html("", "notice")
            self.guide = html("", "guide")
            self.area = el("contents")
        self.show("City")
        self.last = perf_counter_ns()
        self.ready = False
        self.client.on_connect(self.connect)
        ui.on("visibilitychange", self.hide, args=[])
        ui.timer(0.05 if hosted else 0.035, self.pulse)

    def touch(self):
        self.last_activity = perf_counter_ns()

    def connect(self):
        self.touch()
        self.ready = True
        self.last = perf_counter_ns()

    def hide(self):
        if self.page == "Circuit Studio":
            self.desk.pause()
        if self.running or self.auto_steps:
            self.running = False
            self.auto_steps = 0
            self.refresh()

    def show(self, page, circuit=False):
        self.page = page
        self.toolbar.visible = page != "Circuit Studio" and not circuit
        if page == "Circuit Studio" or circuit:
            self.desk.running = False
            self.running = self.s.demo = False
            self.auto_steps = 0
        else:
            self.desk.running = False
        for name, btn in self.nav.items():
            if name == page:
                btn.props("aria-current=page")
            else:
                btn.props(remove="aria-current")
        self.handlers = []
        self.area.clear()
        with self.area:
            if page == "City":
                self.city()
            elif page == "Circuit Studio":
                self.desk.show()
            elif page == "FSM Studio":
                Studio(self)
            elif page == "Logic Analyzer":
                if circuit:
                    inspect_trace(self)
                else:
                    Analyzer(self)
            elif page == "Compare":
                Compare(self)
        self.refresh()

    def refresh(self):
        s = self.s
        w = s.world
        self.run_button.content = icon("pause" if self.running else "play") + (
            "Pause" if self.running else "Run"
        )
        self.tour.content = icon("circle-play") + ("End demo" if s.demo else "Guided demo")
        self.preset(s.preset)
        for speed, b in self.speeds.items():
            b.props(f'aria-pressed="{str(self.speed == speed).lower()}"')
        self.time.content = f'<span class="status-dot {"" if self.running else "off"}"></span><time aria-label="Simulation clock">{clock(w.tick)}</time>'
        n = sum(e.tick == w.tick + 1 for e in s.pending)
        self.notice.visible = bool(n)
        self.notice.content = f"{n} queued for tick {w.tick + 1}" + (
            " · Run or step to apply" if not self.running else ""
        )
        self.guide.visible = s.demo
        if s.demo:
            k = chapter(w.tick)
            title, body = CHAPTERS[k]
            if self.auto_steps:
                body = "Paused on yellow. Stepping through the next three clock edges."
            self.guide.content = (
                f"{icon('circle-play')}<strong>{k + 1}/6 · {title}</strong><span>{body}</span>"
            )
        for update in self.handlers:
            update()

    def pulse(self):
        if not self.ready or not self.client.has_socket_connection:
            self.last = perf_counter_ns()
            return
        now = perf_counter_ns()
        if (
            self.hosted
            and now - self.last_activity > 300_000_000_000
            and (self.running or self.desk.running or self.auto_steps)
        ):
            self.hide()
            ui.notify("Paused after five minutes of inactivity. Select Run to resume.")
        elapsed = min(now - self.last, 2_000_000_000) if self.hosted else now - self.last
        self.last = now
        if self.page == "Circuit Studio":
            self.desk.pulse(elapsed)
            return
        if self.auto_steps and now >= self.resume:
            self.s.advance()
            self.auto_steps -= 1
            self.resume = now + 1_400_000_000
            if not self.auto_steps:
                self.running = True
                self.s.clock.remainder = 0
            self.refresh()
        elif self.running:
            ticks = self.s.clock.elapse(elapsed, self.speed)
            if ticks:
                for _ in range(ticks):
                    self.s.advance()
                    if self.s.demo:
                        self.guide_edge(now)
                        if not self.running:
                            break
                self.refresh()

    def guide_edge(self, now):
        t = self.s.world.tick
        if 30 <= t < 45 and not self.tour_pause and self.s.world.junctions[0].c.phase % 3 == 1:
            self.tour_pause = True
            self.running = False
            self.auto_steps = 3
            self.resume = now + 3_000_000_000
        if t == 45:
            self.speed = 2
        if t == 75:
            self.show("Compare")
        if t == 101:
            self.show("FSM Studio")
        if t >= 125:
            self.running = self.s.demo = False
            self.speed = 1

    def toggle(self):
        self.auto_steps = 0
        self.running = not self.running
        if self.running:
            self.last = perf_counter_ns()
            self.s.clock.remainder = 0
            self.s.advance()
        self.refresh()

    def single(self):
        self.running = False
        self.auto_steps = 0
        self.s.advance()
        self.refresh()

    def set_speed(self, v):
        self.speed = v
        self.refresh()

    def reset(self):
        self.running = False
        self.auto_steps = 0
        self.s.reset()
        self.refresh()

    def replay(self):
        self.auto_steps = 0
        self.s.replay()
        self.running = True
        self.last = perf_counter_ns()
        self.show("City")

    def scenario(self, preset):
        self.selected = 0
        self.s.preset = preset
        self.reset()
        self.last = perf_counter_ns()
        self.running = True
        self.show("City")

    def demo(self):
        self.speed = 1
        self.auto_steps = 0
        if self.s.demo:
            self.s.demo = False
            self.refresh()
            return
        self.selected = 0
        self.s.preset = "mixed"
        self.s.mode = "adaptive"
        self.s.reset(demo=True, definition=reference())
        self.running = True
        self.tour_pause = False
        self.last = perf_counter_ns()
        self.show("City")

    def select(self, k):
        self.selected = k
        self.refresh()

    def send(self, kind, value, count=1):
        self.s.schedule(kind, self.selected, value, count)
        self.refresh()

    def city(self):
        with el("workspace", "main"):
            with el("panel city-map", "section").props('aria-label="Traffic network"'):
                with el("map-canvas"):
                    self.scene = el("scene")
                    with self.scene:
                        self.layer = html("", "motion-layer")
                        sites = []
                        for k, (x, y) in enumerate(NODES):
                            a, b = project(x, y)
                            site = button(
                                label(k), partial(self.select, k), classes="city-site"
                            ).props(f'aria-label="Select junction {label(k)}"')
                            site.style(f"left:{50 + a / 16}%;top:{50 + b / 10.8}%")
                            sites.append(site)
                    with el("camera"):
                        button("", partial(self.camera, 1.35), "plus", "icon", "Zoom in")
                        button("", partial(self.camera, 1 / 1.35), "minus", "icon", "Zoom out")
                        button("", partial(self.camera, 0), "scan", "icon", "Fit city")
                    self.camera(1)
                    self.scene.on(
                        "mousemove",
                        self.pan,
                        args=["buttons", "movementX", "movementY"],
                        throttle=0.025,
                    )
                    with el("injection"):
                        menu(
                            "Approach from",
                            DIRECTIONS,
                            self.direction,
                            lambda v: setattr(self, "direction", v),
                        )
                        button(
                            "Traffic",
                            lambda: self.send("arrival", self.direction, 5),
                            "plus",
                            title="Add five vehicles from this approach",
                        )
                        button(
                            "Ambulance",
                            lambda: self.send("ambulance", self.direction),
                            "ambulance",
                            "ambulance",
                        )
                        button("Fault", self.fault, "triangle-alert", title="Fault injection")
                    priority = button("", self.cancel, classes="priority")
                metrics = button("", self.metrics, classes="stats").props(
                    'aria-label="Network metrics and definitions"'
                )
            with el("panel inspector", "section") as panel:
                with el("", "header"):
                    title = html("", "", "h2")
                    mode = menu("Controller mode", MODES, self.s.mode, partial(self.send, "mode"))
                info = html()
                recover = button(
                    "Recover", partial(self.send, "fault", "recover"), classes="recover"
                )
            with el("panel trace", "section") as trace:
                with el("", "header"):
                    trace_heading = html("", "", "h2")
                    button(
                        "Expand",
                        partial(self.show, "Logic Analyzer"),
                        "arrow-up-right",
                        "text-btn reverse",
                    )
                plot = html("", "trace-plot")
            with el("panel events", "section"):
                with el("", "header"):
                    html(icon("list-tree") + "Event log", "", "h2")
                    button(
                        "View all",
                        lambda: popup("Recent events", entries(self.s.log)),
                        "arrow-up-right",
                        "text-btn reverse",
                    )
                events = html("", "entries")
        last = [None]

        def update():
            s = self.s
            w = s.world
            j = w.junctions[self.selected]
            tag = f'<span class="tag">{label(j.id)}</span>'
            key = (w.tick, id(w), j.id, self.running, self.speed)
            if key != last[0]:
                fraction = self.s.clock.remainder / 2_000_000_000
                self.layer.content = traffic(
                    w, j.id, 1 / self.speed if self.running else 0, fraction, inline=False
                )
                last[0] = key
            for k, site in enumerate(sites):
                site.props(f'aria-pressed="{str(self.selected == k).lower()}"')
            priority.visible = bool(j.requests)
            if j.requests:
                priority.content = f"Ambulance #{j.requests[0][0]} · Cancel priority"
            recover.visible = j.c.fault
            metrics.content = stats_bar(stats(w))
            panel.props(f'aria-label="Controller {label(j.id)}"')
            title.content = icon("cpu") + "Controller " + tag
            mode(s.mode)
            info.content = inspector(j, s.program)
            trace.props(f'aria-label="Live trace {label(j.id)}"')
            trace_heading.content = icon("chart-no-axes-combined") + "Logic analyzer " + tag
            plot.content = preview(s.trace, j.id)
            events.content = entries(list(s.log)[:5])

        self.handlers.append(update)

    def camera(self, factor):
        self.zoom = max(1, min(3, self.zoom * factor))
        if self.zoom == 1:
            self.offset = (0, 0)
        x, y = self.offset
        self.scene.style(
            f"transform:translate(-50%,-50%) translate({x}px,{y}px) scale({self.zoom})"
        )

    def pan(self, event):
        if self.zoom <= 1 or event.args.get("buttons") != 1:
            return
        limit = 125 * (self.zoom - 1)
        self.offset = tuple(
            max(-limit, min(limit, v + event.args[key]))
            for v, key in zip(self.offset, ("movementX", "movementY"), strict=True)
        )
        self.camera(1)

    def cancel(self):
        requests = self.s.world.junctions[self.selected].requests
        if requests:
            self.send("cancel", str(requests[0][0]))

    def fault(self):
        def content(dlg):
            def inject(kind, v):
                self.send(kind, v)
                dlg.close()

            html(
                "<p>Latch the safety interlock. Both signals stay red until you recover through clearance.</p>"
            )
            with el("actions"):
                for v, title in (
                    ("illegal", "Illegal register"),
                    ("conflict", "Conflicting greens"),
                    ("occupied", "Zone timeout"),
                ):
                    button(title, partial(inject, "fault", v))
            html(
                "<p>Simulate a degraded NS detector. This changes sensed demand and leaves the safety guard active.</p>"
            )
            with el("actions"):
                for v in ("on", "off", "normal"):
                    button(
                        "Restore detector" if v == "normal" else "Stuck " + v,
                        partial(inject, "detector", v),
                    )

        popup("Fault injection · " + label(self.selected), content)

    def metrics(self):
        s = stats(self.s.world)
        trips = "".join(
            f"<p>Ambulance #{vid} · {str(t) + ' s from dispatch to exit' if t is not None else 'Unfinished'}</p>"
            for vid, t in s["emergencies"]
        )
        popup(
            "Network metrics",
            f"""
        <p>{s["arrivals"]} arrivals · {s["admitted"]} admitted · {s["pending"]} waiting to enter · {s["unfinished"]} unfinished.</p>
        <p>Queued counts vehicles stopped on roads after motion. The mean is {s["mean_queue"]:.1f} vehicles, with a peak of {s["peak"]}.</p>
        <p>{s["completed"]} trips reached their destination. Throughput counts completions per simulated minute. Average wait is stopped seconds per completed trip. All admitted vehicles accumulated {s["total_wait"]:.1f} s of waiting.</p>
        <p>{s["attempts"]} conflicting proposals. {s["violations"]} effective signal, occupancy, spacing or admission violations.</p>{trips}""",
        )

    def help(self):
        popup(
            "Quick guide",
            """<h3>Follow one intersection</h3><p>Select a blue or dark junction label. The north–south (NS) and east–west (EW) roads take turns on green, with yellow and all red in between.</p>
        <h3>Follow the clock</h3><p>Each step advances one second. Q stores the present phase. D predicts the next one if the inputs hold. The opening view has already simulated 28 seconds. Reset starts from tick zero. Replay repeats your manual events at their original ticks.</p>
        <h3>Try a request</h3><p>Choose where vehicles come from. Add five vehicles or dispatch an ambulance. Changes take effect on the next step. Zoom in and drag to pan.</p><p>All traffic is synthetic. This educational simulation cannot control real signals.</p>""",
        )
