"""Shared half-cycle and event recorder for Circuit Studio and Logic Analyzer."""

import csv
from copy import deepcopy
from html import escape
from io import StringIO
from itertools import product

from nicegui import ui

from .circuit import Engine, word
from .parts import KINDS, compute, memory, ports, successor
from .schematic import color
from .widgets import button, el, html, icon


def channels(e):
    return list(
        dict.fromkeys(
            e.design.probes + [k + ".A" for k, p in e.design.nodes.items() if p.kind == "Probe"]
        )
    )


def export(e):
    f = StringIO()
    w = csv.writer(f)
    signals = channels(e)
    w.writerow(["cycle", "clock", *signals])
    widths = e.ins | e.outs
    for c, lvl, values in e.history:
        w.writerow([c, lvl, *[word(values.get(k), widths.get(k, 1)) for k in signals]])
    return f.getvalue()


def waveform(e, cursor=-1, limit=24):
    frames = list(e.history)
    if cursor < 0:
        cursor = len(frames) - 1
    start = max(0, min(cursor - limit // 2, len(frames) - limit))
    samples = frames[start : start + limit]
    widths = e.ins | e.outs
    dx = 850 / limit
    out = []
    for key in ["CLK", *channels(e)]:
        values = [level if key == "CLK" else data.get(key) for _, level, data in samples]
        bits = widths.get(key, 1)
        v = values[cursor - start]
        name = key
        if key != "CLK":
            p = e.design.nodes[key.split(".")[0]]
            if p.label:
                name = escape(p.label[:12]) + " · " + key
        row = []
        old = None
        for j, n in enumerate(values):
            x = j * dx
            tint = color(n)
            if n is None or bits > 1:
                row.append(
                    f'<rect x="{x + 1}" y="4" width="{dx - 2}" height="21" rx="4" fill="{tint}" opacity=".14"/><text x="{x + dx / 2}" y="18" fill="{tint}" text-anchor="middle">{word(n, bits) if bits <= 4 else "X" if n is None else f"{n:X}"}</text>'
                )
            else:
                y = 5 if n else 24
                path = f"M{x} {old if old is not None else y} V{y} h{dx}"
                row.append(f'<path d="{path}" stroke="{tint}" fill="none"/>')
                old = y
        out.append(
            f'<div><span>{name}</span><b style="color:{color(v)}">{word(v, bits)}</b><svg viewBox="0 0 850 30" preserveAspectRatio="none">{"".join(row)}<path stroke="#629aff" d="M{(cursor - start + 0.5) * dx} 0v30"/></svg></div>'
        )
    return "".join(out)


def component_table(p):
    inputs, outputs = ports(p)
    keys = [k for k in inputs if k != "CLK"]
    state = memory(p)
    if state:
        keys.insert(0, "Q")
    widths = [p.width if k == "Q" else inputs[k] for k in keys]
    if not keys:
        return "<p>Source word set by the switch, clock or mapped environment.</p>"
    if not outputs:
        return "<p>Reads its input word without driving another net.</p>"
    if sum(widths) > 9:
        return "<p>More than nine variable bits. Inspect individual words with a probe.</p>"
    rows = []
    for values in product(*(range(1 << w) for w in widths)):
        i = dict(zip(keys, values, strict=True))
        if state:
            result = [word(successor(p, i, i.pop("Q")), p.width)]
        else:
            y = compute(p, i, 0, 0, {})
            result = [word(y.get(k), w) for k, w in outputs.items()]
        rows.append([word(v, w) for v, w in zip(values, widths, strict=True)] + result)
    return table([*keys, *(["Next Q"] if state else outputs)], rows)


def table(keys, rows):
    return (
        '<div class="table-wrap"><table><tr>'
        + "".join(f"<th>{escape(k)}</th>" for k in keys)
        + "</tr>"
        + "".join("<tr>" + "".join(f"<td>{escape(v)}</td>" for v in row) + "</tr>" for row in rows)
        + "</table></div>"
    )


def expressions(e):
    terms = {}
    for k in e.order:
        p = e.design.nodes[k]
        if p.kind in KINDS["Sources"]:
            terms[k + ".Y"] = p.kind if p.kind in ("HIGH", "LOW") else p.label or k
        if p.kind in KINDS["Logic"]:
            args = [terms.get(e.drivers.get(k + "." + n), "?") for n in ports(p)[0]]
            if "?" not in args:
                s = (
                    f"¬{args[0]}"
                    if p.kind == "NOT"
                    else "(" + (" " + p.kind + " ").join(args) + ")"
                )
                if len(s) < 400:
                    terms[k + ".Y"] = s
    return {
        k: terms[v]
        for k, v in e.drivers.items()
        if v in terms and e.design.nodes[k.split(".")[0]].kind in KINDS["Outputs"]
    }


def truth(d):
    d = deepcopy(d)
    keys = [k for k, p in d.nodes.items() if p.kind in ("Bus", "Button", "Switch")]
    outputs = [k + ".A" for k, p in d.nodes.items() if p.kind in KINDS["Outputs"]]
    if (
        not outputs
        or not keys
        or any(memory(p) or p.kind in ("Sensor", "Clock") for p in d.nodes.values())
        or sum(d.nodes[k].width for k in keys) > 8
    ):
        return "<p>Use combinational logic with up to eight switch, button or bus bits and at least one output.</p>"
    e = Engine(d)
    equations = "".join(f"<p>{k} = {escape(v)}</p>" for k, v in expressions(e).items())
    rows = []
    for values in product(*(range(1 << d.nodes[k].width) for k in keys)):
        for k, v in zip(keys, values, strict=True):
            d.nodes[k].value = v
        e.settle()
        rows.append(
            [word(d.nodes[k].value, d.nodes[k].width) for k in keys]
            + [word(e.values.get(pin), e.ins[pin]) for pin in outputs]
        )
    return equations + table([f"{k} {d.nodes[k].label}" for k in keys] + outputs, rows)


def inspect_trace(dash):
    desk = dash.desk
    e = desk.engine

    def update(cursor):
        cycle, clk, _ = e.history[cursor]
        label.content = f"Sample {cursor + 1} of {len(e.history)} · Cycle {cycle} · CLK {clk}"
        plot.content = waveform(e, cursor)

    with el("panel trace-view"):
        with el("lab-row"):
            html(icon("activity") + "Circuit signals", "", "h2")
            button("Back to editor", lambda: dash.show("Circuit Studio"), "circuit-board")
            button("Traffic signals", lambda: dash.show("Logic Analyzer"), "route")
            button(
                "Export samples",
                lambda: ui.download.content(export(e), "signals.csv", "text/csv"),
                "download",
            )
        label = html("", "lab-info")
        plot = html("", "scope")
        ui.slider(
            min=0,
            max=max(1, len(e.history) - 1),
            value=len(e.history) - 1,
            on_change=lambda ev: update(min(len(e.history) - 1, int(ev.value))),
        ).props('aria-label="Circuit cursor"')
        html(
            "One column per settled change or half-cycle. Wide words are hexadecimal on the trace and binary at the cursor. Return to Circuit Studio to run or step.",
            "lab-info",
        )
        update(len(e.history) - 1)
