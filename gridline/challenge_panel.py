"""Challenge controls and live playback on the editor's own graph."""

from functools import partial
from html import escape

from .challenges import LIFT, PARK, TASKS, allowed, check, solution, starter, vectors
from .scope import table
from .widgets import button, html, popup


class Coach:
    def __init__(self, desk):
        self.desk = desk
        self.task = None
        self.valid = None

    def choose(self):
        def body(dlg):
            def start(task):
                dlg.close()
                self.task = task
                self.draw()
                self.desk.replace(starter(task))
                self.desk.show_scene = False
                self.desk.rebuild()

            for task, (goal, _) in TASKS.items():
                button(task, partial(start, task), "cpu")
                html(goal, "lab-info")

        popup("Choose a challenge", body)

    def end(self):
        self.task = None
        self.draw()

    def draw(self):
        self.area.clear()
        self.valid = None
        self.area.visible = bool(self.task)
        if not self.task:
            return
        goal, hint = TASKS[self.task]
        with self.area:
            html(f"<strong>{self.task}</strong>　{goal}", "brief")
            button("Check design", self.grade, "check-check", "primary")
            button("Requirements", self.rules, "list-tree")
            button("Hint", lambda: popup("Hint", f"<p>{hint}</p>"))
            button("Worked example", self.reference)
            self.demo = button("Try live", self.play, "play")
            self.demo.visible = False
            button("", self.end, "x", "icon", "End challenge")
            self.result = html("", "grade")

    def rules(self):
        task = self.task
        d = starter(task)
        parts = ", ".join(sorted(allowed(task))) if len(allowed(task)) < 35 else "Entire library"
        pins = " · ".join(f"{p.channel or p.label or p.kind} ({p.kind})" for p in d.nodes.values())
        desc = f"<p>{TASKS[task][0]}</p><p>Keep these terminals and labels</p><p>{pins}</p><p>Available components</p><p>{parts}</p>"
        cases = vectors(task)
        if cases:
            desc += table(
                ["Input " + ("A B S" if len(cases[0][0]) == 3 else "A"), "Y"],
                [
                    [" ".join(map(str, v)), format(y, f"0{d.nodes[list(d.nodes)[-1]].width}b")]
                    for v, y in cases
                ],
            )
        popup("Design requirements", desc)

    def reference(self):
        self.desk.replace(solution(self.task))

    def invalidate(self):
        if self.task:
            self.valid = None
            self.demo.visible = False
            self.result.content = ""

    def grade(self):
        d = self.desk
        d.pause()
        ok, detail = check(self.task, d.d)
        self.result.content = f'<b class="{"pass" if ok else "fail"}">{"PASS" if ok else "FAIL"}</b> · {escape(detail)}'
        self.demo.content = "Try live"
        self.valid = d.d.dump() if ok else None
        self.demo.visible = ok
        self.index = 0

    def play(self):
        d = self.desk
        if d.d.dump() != self.valid:
            self.grade()
            if not self.valid:
                return
        cases = vectors(self.task)
        if cases:
            values, _ = cases[self.index % len(cases)]
            for label, v in zip("ABS", values, strict=False):
                p = next(p for p in d.d.nodes.values() if p.label == label)
                d.input(p, v)
            self.index += 1
            self.valid = d.d.dump()
            self.demo.content = "Next vector"
        else:
            if d.d.scene != "Bench" and not d.show_scene:
                d.split()
            if self.task == LIFT:
                d.trigger("L2")
                d.trigger("L4")
            if self.task == PARK:
                for _ in range(5):
                    d.trigger("Arrival")
            if not d.running:
                d.toggle()
