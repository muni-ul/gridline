"""Small HTML fragments composed only from local artwork and escaped content."""

import json
from functools import partial
from html import escape
from pathlib import Path

from nicegui import ui

ASSETS = Path(__file__).resolve().parents[1] / "assets"
ICONS = json.loads((ASSETS / "icons.json").read_text(encoding="utf-8"))


def icon(name):
    if not name:
        return ""
    return f'<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>'


def label(index):
    return f"J-{index + 1:02}"


def clock(t):
    return f"{t // 3600:02}:{t // 60 % 60:02}:{t % 60:02}"


def el(classes="", tag="div"):
    return ui.element(tag).classes(classes)


def html(markup="", classes="contents", tag="div"):
    return ui.html(markup, tag=tag, sanitize=False).classes(classes)


def button(text, callback, symbol="", classes="", title=""):
    b = html(icon(symbol) + escape(text), classes, "button").on("click", callback, args=[])
    if title:
        b.props(f'title="{title}"')
        if not text:
            b.props(f'aria-label="{title}"')
    return b


def menu(name, options, selected, callback, symbol=""):
    with el("dropdown", "button").props(f'aria-label="{name}" aria-haspopup="menu"'):
        content = html(tag="span")

        def show(key):
            content.content = icon(symbol) + escape(options[key]) + icon("chevron-down")

        def choose(key):
            show(key)
            callback(key)

        with ui.menu().classes("popup-list"):
            for key, text in options.items():
                if key == name == selected:
                    continue
                ui.menu_item(text, on_click=partial(choose, key))
        show(selected)
    return show


def popup(title, content):
    with ui.dialog() as dlg, el("dialog-content panel"):
        with el("", "header"):
            html(escape(title), "", "h2")
            button("", dlg.close, "x", "icon", "Close")
        if callable(content):
            content(dlg)
        else:
            html(content)
    dlg.on("hide", dlg.delete, args=[])
    dlg.open()


def bits(code):
    digits = "".join(f'<b class="{"high" if v == "1" else ""}">{v}</b>' for v in code)
    return f'<span class="bits" aria-label="{code}">{digits}</span>'


def node(sid, name):
    return f"<b>{escape(sid)}</b><span>{escape(name)}</span>"


def state_graph(p, active):
    cells = ""
    for k in (0, 1, 2, 5, 4, 3):
        cells += f'<div class="cell p{k}"><div class="node {"active" if k == active else ""}">{node(p.ids[k], p.names[k])}</div><span class="link">{icon("arrow-right")}</span></div>'
    return f'<div class="cycle">{cells}</div>'


def inspector(j, p):
    c, i = j.c, j.inputs
    color = c.lamps[0] if c.lamps[0] != "R" else c.lamps[1]
    if c.fault:
        state = f'<div class="fault-strip">{icon("shield-check")}<div><strong>All red · {escape(c.reason)}</strong><br>Tick {c.fault_tick} · Q {c.q} · raw NS/EW {c.raw[0]}/{c.raw[1]}</div></div>'
    else:
        state = f"""<div class="phase-summary"><div class="row"><span class="phase {color}"><i></i>{p.ids[c.phase]} · {escape(p.names[c.phase])}</span><span class="elapsed">{icon("timer")}{c.elapsed} s</span></div>
        <div class="row registers">Current Q {bits(c.q)}{icon("arrow-right")}Next D {bits(c.d)}</div></div>"""

    def pair(title, bit, count=None):
        info = f"<small>{count} queued</small>" if count is not None else ""
        return f'<div class="pair"><span>{title}</span>{info}<b class="bit {"on" if bit else ""}">{int(bit)}</b></div>'

    def lamp(axis, value):
        lights = "".join(f'<i class="{"lit" if x == value else ""}"></i>' for x in "RYG")
        name = {"R": "Red", "G": "Green", "Y": "Yellow"}[value]
        return f'<div class="pair"><span>{axis}</span><span class="lamp {value}">{lights}<b>{name}</b></span></div>'

    reason = c.reason if j.detector == "normal" else "Degraded · NS stuck " + j.detector
    return (
        state
        + f"""
    <div class="graph"><div class="eyebrow">State machine</div>{state_graph(p, -1 if c.fault else c.phase)}</div>
    <div class="io"><div><div class="eyebrow">Inputs</div>
    {pair("NS sensor", i.ns_sensor, i.ns)}{pair("EW sensor", i.ew_sensor, i.ew)}
    {pair("Emergency", i.ns_emergency or i.ew_emergency)}</div>
    <div><div class="eyebrow">Outputs</div>{lamp("NS", c.lamps[0])}{lamp("EW", c.lamps[1])}{pair("All red", c.lamps == "RR")}</div></div>
    <div class="reason">{icon("radio")}<span>{escape(reason)}</span>{icon("chevron-right")}<span>Zone {"clear" if i.clear else "busy"}</span></div>"""
    )


def stats_bar(s):
    wait = "—" if s["mean_wait"] is None else f"{s['mean_wait']:.1f}"
    fields = [
        ("car-front", "Queued", s["queued"], ""),
        ("check-check", "Completed", s["completed"], ""),
        ("timer", "Avg. wait", wait, "s"),
        ("gauge", "Throughput", f"{s['throughput']:.1f}", "/min"),
        ("shield-check", "Conflicts", s["violations"], ""),
    ]
    return "".join(
        f'<span class="stat"><span>{icon(sym)}{name}</span><b>{value}<small>{unit}</small></b></span>'
        for sym, name, value, unit in fields
    )


def entries(log):
    return "".join(
        f'<div class="entry"><time>{clock(tick)}</time><b>{label(idx)}</b><span>{escape(text)}</span></div>'
        for tick, idx, text in log
    )


def wave(name, data, count, color):
    offset = count - len(data)
    stride = 10
    if name == "CLK":
        stride = 5
        data = [1, 0] * len(data)
    path = "".join(
        (f"M{offset * 10} " if k == 0 else "V") + str(3 if v else 16) + f"h{stride}"
        for k, v in enumerate(data)
    )
    return f"""<div class="track"><span style="color:{color}">{name}</span><svg viewBox="0 0 {count * 10} 20" preserveAspectRatio="none" aria-hidden="true"><path d="{path}V19H{offset * 10}Z" fill="{color}" fill-opacity=".045"/><path d="{path}" stroke="{color}" stroke-width="1.6" fill="none" vector-effect="non-scaling-stroke"/></svg></div>"""


def preview(trace, selected):
    data = [js[selected].c.lamps for _, js in list(trace)[-24:]]
    end = trace[-1][0]
    tracks = wave("CLK", data, 24, "#69a9ff")
    for name, value, color in (
        ("NS_G", "GR", "#45deae"),
        ("EW_G", "RG", "#45deae"),
        ("ALL_RED", "RR", "#ff7b87"),
    ):
        tracks += wave(name, [x == value for x in data], 24, color)
    axis = "".join(
        "<span>" + (f"{t}s" if t >= 0 else "") + "</span>" for t in range(end - 24, end + 1, 4)
    )
    return f'<div class="tracks">{tracks}</div><div class="axis">{axis}</div>'
