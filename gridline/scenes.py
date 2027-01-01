"""Top-down and cutaway instruments drawn from sampled machine state."""

from .machines import Garage, Lift
from .schematic import display7


def box(x, y, w, h, fill, r=4):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}"/>'


def tag(x, y, s, fill="#b5c8e4", size=13):
    return f'<text x="{x}" y="{y}" text-anchor="middle" fill="{fill}" style="font:600 {size}px IBM Plex Mono,monospace">{s}</text>'


def car(x, y, index=0):
    c = ("#55c4ff", "#ff8664", "#ffcf65", "#ecf3ff", "#65e4b5")[index % 5]
    return (
        f'<g transform="translate({x} {y})">'
        + box(-14, -26, 30, 54, "#09101d", 8)
        + box(-14, -28, 28, 53, c, 8)
        + box(-12, -17, 24, 32, "#0f2139", 6)
        + box(-10, -8, 20, 15, c)
        + box(-11, -27, 7, 3, "#fff")
        + box(4, -27, 7, 3, "#fff")
        + box(-11, 22, 7, 3, "#f04959")
        + box(4, 22, 7, 3, "#f04959")
        + "</g>"
    )


def barrier(x, y, angle, old, dur):
    arm = box(-3, -3, 84, 6, "#f4f5ff", 1) + "".join(
        box(i, -3, 9, 6, "#f44960", 0) for i in range(6, 80, 18)
    )
    return f'<g transform="translate({x} {y})"><g transform="rotate({angle})"><animateTransform attributeName="transform" type="rotate" from="{old}" to="{angle}" dur="{dur}s" fill="freeze"/>{arm}</g><circle r="8" fill="#a4b8d9"/><circle r="4" fill="#344461"/></g>'


def garage(m, dur):
    out = box(25, 20, 370, 278, "#1c2a3e", 12) + box(34, 29, 352, 258, "#121e31")
    for n in range(8):
        x, y = 82 + 84 * (n % 4), 76 + 165 * (n // 4)
        out += box(x - 36, y - 40, 72, 79, "#42556e") + box(x - 34, y - 38, 68, 75, "#233448")
        out += car(x, y, n) if n < m.parked - m.enter else tag(x, y + 5, f"P{n + 1:02}", "#79a0c5")
    out += box(43, 129, 467, 60, "#31405a") + tag(
        209, 165, "‹   ‹   ‹        IN        ‹   ‹   ‹", "#98b9e6"
    )
    out += barrier(390, 126, 0 if m.permit else 90, 0 if m.last else 90, dur)
    if m.enter or m.exit:
        n = m.parked - m.enter
        x, y = 82 + 84 * (n % 4), 76 + 165 * (n // 4)
        path = f"458,159;{x},159;{x},{y}" if m.enter else f"{x},{y};{x},159;0,159"
        out += f'<g><animateTransform attributeName="transform" type="translate" values="{path}" dur="{dur}s" fill="freeze"/>{car(0, 0, n)}</g>'
    if m.waiting:
        out += '<g transform="translate(458 159) rotate(-90)">' + car(0, 0, 2) + "</g>"
    out += (
        box(416, 24, 80, 85, "#07101d")
        + display7(m.segments, 456, 62, 1.15)
        + tag(456, 101, "COUNT", "#91accd", 11)
    )
    out += (
        tag(453, 231, f"{m.parked} / 8", "#67edc4", 17)
        + tag(453, 250, "Parked")
        + tag(453, 282, f"Wait {m.waiting}")
    )
    return out


def lift(m, dur):
    out = box(55, 12, 408, 294, "#1a293e") + box(166, 12, 152, 294, "#070e1a")
    for level in range(4):
        y = 265 - 70 * level
        out += box(61, y - 30, 96, 58, "#273952") + box(327, y - 30, 129, 58, "#24364d")
        out += tag(109, y + 7, f"L{level + 1}", "#64e7c3" if m.floor == level else "#91abcd", 21)
        for j in range(3):
            out += box(338 + j * 39, y - 21, 29, 32, "#123052") + box(
                340 + j * 39, y - 19, 25, 4, "#80c3fa"
            )
        out += box(58, y + 28, 103, 4, "#627993") + box(323, y + 28, 136, 4, "#627993")
        if m.calls & (1 << level):
            out += box(137, y - 5, 10, 10, "#ffe584")
    out += box(188, 13, 3, 276, "#385270") + box(291, 13, 3, 276, "#385270")
    y = 265 - m.floor * 70
    out += f'<g transform="translate(0 {y})"><animateTransform attributeName="transform" type="translate" from="0 {265 - m.last * 70}" to="0 {y}" dur="{dur}s" fill="freeze"/>'
    out += box(179, -31, 126, 62, "#67debc") + box(182, -28, 120, 56, "#152538")
    w = 15 if m.open else 55
    out += (
        box(185, -25, w, 50, "#677f9e")
        + box(299 - w, -25, w, 50, "#829cb9")
        + box(208, -10, 68, 20, "#112034")
        + tag(242, 4, "OPEN" if m.open else "SHUT", "#7dedcb")
        + "</g>"
    )
    return out


def rail(m, dur):
    out = box(0, 0, 520, 320, "#132d31")
    for x in (32, 89, 148, 376, 437, 492):
        for y in (45, 265):
            out += f'<circle cx="{x}" cy="{y}" r="25" fill="#0e242b"/><circle cx="{x - 3}" cy="{y - 6}" r="21" fill="#20504a"/><circle cx="{x - 6}" cy="{y - 9}" r="14" fill="#28635a"/>'
    out += box(199, 0, 122, 320, "#30405a") + box(205, 0, 110, 320, "#1c293e")
    for y in range(0, 320, 29):
        out += box(259, y, 3, 16, "#7487a3")
    out += box(0, 119, 520, 78, "#29374b")
    for x in range(0, 520, 19):
        out += box(x, 125, 9, 66, "#111d2b", 1)
    for y in (138, 174):
        out += box(0, y, 520, 6, "#a6b5c7")
    for n in range(min(m.queue, 2)):
        out += car(288, 251 + 59 * n, n)
    if m.car or m.last_car:
        y = 252 - (m.car or 4) * 53
        out += (
            f'<g transform="translate(0 {y})"><animateTransform attributeName="transform" type="translate" from="0 {252 - m.last_car * 53}" to="0 {y}" dur="{dur}s" fill="freeze"/>'
            + car(288, 0)
            + "</g>"
        )
    for x, y in ((335, 214), (185, 101)):
        out += barrier(
            x,
            y,
            (90 if x > 260 else -90) + 45 * m.gate,
            (90 if x > 260 else -90) + 45 * m.last_gate,
            dur,
        )
        out += (
            f'<circle cx="{x}" cy="{y + 17}" r="8" fill="{"#ff5168" if m.light else "#485771"}"/>'
        )
    if m.train >= 0:
        x = 74 * m.train - 80
        out += f'<g transform="translate({x} 0)"><animateTransform attributeName="transform" type="translate" from="{74 * max(0, m.last_train) * 1 - 80 if m.train else -80} 0" to="{x} 0" dur="{dur}s" fill="freeze"/>'
        for n in (0, -97, -194):
            out += (
                box(n - 37, 132, 92, 52, "#e4eff9", 9)
                + box(n - 29, 136, 72, 43, "#5f8fb6", 7)
                + box(n + 26, 139, 14, 37, "#0f2336")
                + box(n - 26, 143, 43, 30, "#a3bcda")
            )
        out += "</g>"
    return out + box(10, 10, 173, 29, "#0b1725") + tag(96, 30, f"Road passes  {m.passed}")


def scene(machine, dur):
    body = lift if isinstance(machine, Lift) else garage if isinstance(machine, Garage) else rail
    return f'<svg viewBox="0 0 520 320" class="plant-art">{body(machine, dur)}</svg>'
