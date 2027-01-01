"""Live visual projections of the physical simulation."""

from functools import partial
from html import escape

from .circuit import word
from .city import traffic
from .plant import MAPS
from .scenes import scene
from .widgets import button, el, html, icon, menu


def setup(desk):
    with el("panel env") as desk.env:
        with el("", "header"):
            desk.heading = html("", "", "h2")
            button("Edit", desk.split, "sliders-horizontal", "text-btn")
        desk.stage = html("", "stage")
        desk.actions = el("lab-row env-actions")
        desk.report = html("", "io-read")
    layout(desk)


def layout(desk):
    name = desk.d.scene
    split = name != "Bench" and desk.show_scene
    desk.grid.classes(add="divided" if split else "", remove="" if split else "divided")
    desk.env.visible = split
    desk.split_btn.visible = name != "Bench" and not split
    desk.env_menu(name)
    desk.actions.clear()
    desk.heading.content = icon("building-2") + name
    with desk.actions:
        if desk.plant.machine:
            for cmd in desk.plant.machine.buttons:
                button(cmd, partial(desk.trigger, cmd))
        if name in ("Priority", "Intersection"):
            for cmd in ("Cars N", "Cars W", "Amb N", "Amb W"):
                button(cmd, partial(desk.trigger, cmd))


def update(desk):
    plant = desk.plant
    if not desk.env.visible:
        return
    if plant.machine:
        desk.stage.content = scene(plant.machine, min(0.55, 0.8 / desk.d.hz))
    w = plant.world
    if w:
        c = w.junctions[0].c
        desk.stage.content = f'<div class="live-network">{traffic(w, 0, 1 / desk.d.hz if desk.running else 0, inline=False)}</div><div class="road-info">J-01 · NS {c.lamps[0]}　EW {c.lamps[1]} · {w.metrics.completed} trips</div>'
    sensors, outputs = MAPS[plant.name]
    missing = [key for key, value in plant.commands().items() if value is None]
    status = (
        ("Check mapping or unknown signal: " + ", ".join(missing)) if missing else plant.message
    )
    desk.report.content = f"<div>{escape(status)}</div>" + "".join(
        f"<span>{k} <b>{word(data.get(k), width)}</b></span>"
        for group, data in ((sensors, desk.engine.sensors), (outputs, plant.commands()))
        for k, width in group.items()
    )


def mapping(desk, k, p):
    if p.kind not in ("Sensor", "Actuator"):
        return
    options = {
        "": "Unmapped",
        **{ch: f"{ch} · {w}b" for ch, w in MAPS[desk.d.scene][p.kind == "Actuator"].items()},
    }

    def choose(channel):
        desk.remember()
        p.channel = channel
        if channel:
            p.width = MAPS[desk.d.scene][p.kind == "Actuator"][channel]
        desk.rebuild()

    menu("Map terminal", options, p.channel if p.channel in options else "", choose)
