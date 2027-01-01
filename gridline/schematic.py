"""Schematic geometry shared by rendering, placement and hit testing."""

from html import escape

from .circuit import word
from .parts import KINDS, ports

HIGH, LOW, UNKNOWN = "#54e6bc", "#779cc9", "#ffc36b"


def color(v):
    return UNKNOWN if v is None else HIGH if v else LOW


def height(p):
    return max(64, 24 * max(map(len, ports(p))) + 20)


def rotate(p, x, y):
    for _ in range(p.turn):
        x, y = -y, x
    return p.x + x, p.y + y


def pins(design):
    return {
        f"{k}.{name}": rotate(p, side * 64, 24 * i - 12 * (len(bank) - 1))
        for k, p in design.nodes.items()
        for side, bank in zip((-1, 1), ports(p), strict=True)
        for i, name in enumerate(bank)
    }


def route(a, b):
    x, y = a
    u, v = b
    if u >= x + 24:
        spread = min(18, (u - x - 24) / 3)
        mid = round((x + u) / 2 + spread * ((int(y) // 12) % 5 - 2) / 2)
        if u - x > 250 and abs(y - v) > 120:
            mid = u - 26
        return [a, (mid, y), (mid, v), b]
    mid = min(y, v) - 56 if abs(y - v) < 60 else (y + v) / 2
    return [a, (x + 16, y), (x + 16, mid), (u - 16, mid), (u - 16, v), b]


def glyph(k):
    if k == "NOT":
        shape = '<path d="M-20 -20L16 0L-20 20Z"/>'
    elif k.endswith("AND"):
        shape = '<path d="M-22 -20H0A20 20 0 0 1 0 20H-22Z"/>'
    else:
        shape = '<path d="M-23 -20Q7 -20 23 0Q7 20 -23 20Q-5 0 -23 -20Z"/>'
        if k.startswith("X"):
            shape += '<path d="M-30 -20Q-12 0 -30 20" fill="none"/>'
    if k in ("XNOR", "NAND", "NOR", "NOT"):
        shape += f'<circle cx="{21 if k == "NOT" else 26}" r="4" fill="#141d2c"/>'
    return shape


def display7(v, x=0, y=0, scale=1):
    lines = [
        "M-8 -19H8",
        "M11 -16V-3",
        "M11 3V16",
        "M-8 19H8",
        "M-11 3V16",
        "M-11 -16V-3",
        "M-8 0H8",
    ]
    return (
        f'<g transform="translate({x} {y}) scale({scale})">'
        + "".join(
            f'<path d="{line}" style="stroke:{UNKNOWN if v is None else HIGH if v & (64 >> i) else "#243348"};stroke-width:4;stroke-linecap:round"/>'
            for i, line in enumerate(lines)
        )
        + "</g>"
    )


def symbol(p, v):
    k = p.kind
    if k in KINDS["Logic"]:
        return '<g stroke="#98bfff" fill="#263e65">' + glyph(k) + "</g>"
    if k == "Seven segment":
        return display7(v)
    if k == "Traffic light" and v is not None:
        return "".join(
            f'<circle cx="{(i - 1) * 25}" r="9" fill="{c if v & (4 >> i) else "#263446"}"/>'
            for i, c in enumerate(("#ff7183", "#ffc56c", HIGH))
        )
    if k in ("Switch", "Button"):
        return f'<rect x="-25" y="-13" width="50" height="26" rx="13" fill="{color(v)}" opacity=".3"/><circle cx="{12 if v else -12}" r="10" fill="{color(v)}"/>'
    if k == "LED":
        return f'<circle r="21" fill="{color(v)}" opacity=".12"/><circle r="12" fill="{color(v) if v != 0 else "#354863"}" stroke="{color(v)}"/>'
    if k in ("Display", "Bus", "Probe", "Sensor", "Actuator", "HIGH", "LOW", "Clock"):
        s = word(v, p.width)
        return (
            f'<text y="5" fill="{color(v)}" style="font-size:{min(16, 122 / len(s))}px">{s}</text>'
        )
    return (
        f'<text y="4" fill="#e6eefa" style="font-size:{min(13, 82 / len(k))}px">{escape(k)}</text>'
    )


def draw(view):
    d, e = view.d, view.engine
    xy = pins(d)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" class="circuit-svg"><g transform="translate({view.dx} {view.dy}) scale({view.zoom})">'
    ]
    for idx, (a, b) in enumerate(d.wires):
        if a not in xy or b not in xy:
            continue
        path = "M" + " L".join(f"{x} {y}" for x, y in route(xy[a], xy[b]))
        v = e.values.get(b)
        active = idx == view.wire or any(t.split(".")[0] in view.selected for t in (a, b))
        if active:
            out.append(
                f'<path d="{path}" stroke="#438aff" style="stroke-width:8" opacity=".32" fill="none"/>'
            )
        out.append(
            f'<path class="net" d="{path}" stroke="{color(v)}" style="stroke-width:{3 if active else 2}" fill="none"/>'
        )
        if a in view.changed:
            out.append(f'<path class="pulse-wire" d="{path}" stroke="#fff" fill="none"/>')
    if view.preview and view.source in xy:
        line = "M" + " L".join(f"{x} {y}" for x, y in route(xy[view.source], view.preview))
        out.append(f'<path d="{line}" stroke="#7daeff" stroke-dasharray="5 5" fill="none"/>')
    for key, p in d.nodes.items():
        h = height(p)
        sel = key in view.selected
        v = e.values.get(f"{key}." + next(iter(ports(p)[1]), "A"))
        border = "#66a9ff" if sel else "#3a506c"
        if key + ".Q" in view.changed:
            border = HIGH
        label = escape((p.label or p.channel or p.kind)[:16])
        out.append(
            f'<g data-part="{key}" transform="translate({p.x} {p.y}) rotate({90 * p.turn})"><rect x="-54" y="{-h / 2}" width="108" height="{h}" rx="10" fill="{"#193053" if sel else "#152131"}" stroke="{border}"/><text y="{-h / 2 - 10}" fill="{"#89beff" if sel else "#bdcde1"}">{label}</text>{symbol(p, v)}'
        )
        for side, bank in zip((-1, 1), ports(p), strict=True):
            for idx, (name, width) in enumerate(bank.items()):
                pin = f"{key}.{name}"
                val = e.values.get(pin)
                y = 24 * idx - 12 * (len(bank) - 1)
                text = word(val, width)
                if view.source == pin:
                    out.append(f'<circle cx="{side * 64}" cy="{y}" r="11" fill="#438aff"/>')
                out.append(
                    f'<path d="M{side * 54} {y}h{side * 10}" stroke="{color(val)}"/><circle data-pin="{pin}" cx="{side * 64}" cy="{y}" r="5" fill="#101722" stroke="{color(val)}"/><text x="{side * 68}" y="{y - 9}" class="pin-value" style="font-size:{min(12, 72 / width)}px" fill="{color(val)}">{text}</text>'
                )
                if len(bank) > 1 or name not in ("A", "Y"):
                    out.append(
                        f'<text class="pin-name" x="{side * 43}" y="{y + 3}" fill="#a2b6cc">{name}</text>'
                    )
        out.append("</g>")
    return "".join(out) + "</g></svg>"
