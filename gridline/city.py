"""Isometric model-space artwork and the per-edge SVG motion layer."""

from functools import lru_cache
from math import cos, radians, sin
from random import Random

from .network import NODES, XS, YS

C, S = cos(radians(31)), sin(radians(31))
TILT, LIFT = 0.67, 0.74236
VIEW = "-800 -540 1600 1080"


def project(x, y, z=0):
    x -= 500
    y -= 350
    return (C * x - S * y, (S * x + C * y) * TILT - z * LIFT)


def pt(x, y, z=0):
    a, b = project(x, y, z)
    return f"{a:.2f} {b:.2f}"


def ground(x=0, y=0, z=0, rotation=0):
    return f'<g transform="matrix({C:.6f} {S * TILT:.6f} {-S:.6f} {C * TILT:.6f} {pt(x, y, z)}) rotate({rotation})">'


def rect(x, y, w, h, color, r=0):
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{color}"/>'
    )


def dot(x, y, r, color):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}"/>'


def glow(key, color, opacity):
    return f'<radialGradient id="{key}"><stop stop-color="{color}" stop-opacity="{opacity}"/><stop offset="1" stop-color="{color}" stop-opacity="0"/></radialGradient>'


def box(x, y, w, d, z, h, roof, front, side):
    a, b, c = pt(x, y + d, z), pt(x + w, y + d, z), pt(x + w, y, z)
    u, v, t = pt(x, y + d, z + h), pt(x + w, y + d, z + h), pt(x + w, y, z + h)
    return f'<path fill="{front}" d="M{a}L{b} {v} {u}Z"/><path fill="{side}" d="M{b}L{c} {t} {v}Z"/><path fill="{roof}" stroke="#90adce66" stroke-width=".7" d="M{u}L{v} {t} {pt(x, y, z + h)}Z"/>'


def building(x, y, w, d, h, rng):
    roof, front, side, light = rng.choice(
        (
            ("#526a88", "#2b435e", "#182e46", "#98cbff"),
            ("#536078", "#334057", "#1b2536", "#ffc26f"),
            ("#4e6d81", "#244556", "#122437", "#71dbe5"),
            ("#495b74", "#273a55", "#14263a", "#8babff"),
            ("#66748a", "#414d67", "#222e43", "#ffda94"),
        )
    )
    glass = rng.random() < 0.47
    style = rng.randrange(5)
    parts = [box(x, y, w, d, 0, h, roof, front, side)]
    add = parts.append
    floors = max(1, round(h / 11))
    fh = (h - 2) / floors
    for east, size in enumerate((w, d)):
        dx, dy, base = (-S, C * TILT, pt(x + w, y)) if east else (C, S * TILT, pt(x, y + d))
        add(f'<g transform="matrix({dx:.5f} {dy:.5f} 0 {-LIFT} {base})">')
        cols = round(size / (8 if glass else 11))
        width = (size - 5) / cols
        for i in range(floors):
            bottom = 2 + i * fh
            wh = fh * (0.76 if glass else 0.55)
            if glass:
                add(rect(1, bottom - 1, size - 2, wh + 2, "#0e192a"))
            chance = rng.choice((0.26, 0.38, 0.72))
            for k in range(cols):
                sx = 3 + k * width
                ww = width * (0.83 if glass else 0.66)
                on = rng.random() < chance
                if not glass:
                    add(rect(sx - 1, bottom - 1, ww + 2, wh + 2, "#101c29"))
                color = (
                    light + rng.choice(("aa", "df", "94", "fa"))
                    if on
                    else ("#172a40" if east else "#213852")
                )
                add(rect(sx, bottom, ww, wh, color))
                if on:
                    add(rect(sx, bottom + wh - 1, ww, 1, "#fff2db99"))
                if k % 2 == 0:
                    add(rect(sx + ww / 2, bottom, 0.8, wh, "#0c1e3788"))
            add(rect(0, bottom + fh - 1, size, 0.8, "#a1ceff40"))
        if style in (0, 3):
            add(rect(0, h - 2, size, 1.6, light))
        add("</g>")
    add(ground(x, y, h))
    add(rect(3, 3, w - 6, d - 6, "#11213688"))
    if style == 0:
        for row in range(3):
            for col in range(3):
                sw, sd = (w - 17) / 3, (d - 21) / 3
                a, b = 6 + col * (sw + 2), 6 + row * (sd + 4)
                add(rect(a, b + 1, sw, sd + 2, "#09132e"))
                add(rect(a, b, sw, sd, "#48668b"))
                for k in range(4):
                    add(rect(a + 0.6 + k * sw / 4, b + 0.6, sw / 4 - 0.84, sd - 1.2, "#1d385b"))
        add("</g>")
    elif style == 3:
        add("</g>")
        add(box(x + w * 0.14, y + d * 0.16, w * 0.72, d * 0.68, h, 6, roof, front, side))
        add(ground(x + w * 0.14, y + d * 0.16, h + 6))
        add(rect(3, 3, w * 0.72 - 6, d * 0.68 - 6, "#132438"))
        for k in range(4):
            add(
                rect(
                    6 + k * (w * 0.72 - 10) / 4,
                    6,
                    (w * 0.72 - 10) / 4 - 2,
                    d * 0.68 - 12,
                    light + "96",
                )
            )
        add("</g>")
    else:
        add("</g>")
        add(box(x + 10, y + 13, w * 0.31, d * 0.22, h, 6, roof, front, side))
        for k in range(3):
            a, b = x + w * 0.66, y + 12 + k * 11
            add(box(a, b, 11, 8, h, 4, "#647997", "#293955", "#142740"))
            add(
                ground(a + 5, b + 4, h + 4)
                + dot(0, 0, 3, "#223148")
                + dot(0, 0, 1, "#8e9fae")
                + "</g>"
            )
        if h > 55:
            add(
                f'<g transform="translate({pt(x + 16, y + 20, h + 6)})">'
                + rect(0, -20, 1, 20, "#adc2db")
                + dot(0, -20, 7, "url(#beacon)")
                + dot(0, -20, 1.6, "#ff776a")
                + "</g>"
            )
    return "".join(parts)


def street(x, y, length, angle):
    out = [f'<g transform="translate({x} {y}) rotate({angle})">']
    for _ in range(2):
        out.append(rect(35, -23, length - 70, 1, "#536478"))
        out.append(rect(39, -1.56, length - 78, 1, "#d4ab61"))
        out.append(rect(37.2, -22, 1.7, 21, "#d2dbe4"))
        for k in range(7):
            out.append(rect(27, -21 + k * 6.4, 8, 3.6, "#d7dfe4"))
        for i in range(60, length - 54, 92):
            out.append(
                f'<path transform="translate({i} -11)" fill="#acbac8" d="M-9 0L0 -5 -1 -1.5H10V1.5H-1L0 5Z"/>'
            )
            out.append(rect(i + 27, -0.5, 9, 1, "#99a4b6"))
        out.append(f'<g transform="translate({length} 0) rotate(180)">')
    return "".join(out) + "</g></g></g>"


@lru_cache(maxsize=1)
def district():
    """The static art is served once. Road centres are shared with the physics model."""
    rng = Random(9877)
    cols = (-330, *XS, 1330)
    rows = (-430, *YS, 1130)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{VIEW}" width="3200" height="2160"><defs>',
        glow("warm", "#ffba60", 0.77),
        glow("pool", "#ffb562", 0.26),
        glow("water", "#82edff", 0.9),
        glow("beacon", "#ff4654", 0.7),
        glow("cross", "#86bcff", 0.16),
    ]
    for k, (mid, light) in enumerate(
        (
            ("#18604c", "#358064"),
            ("#195345", "#347262"),
            ("#185343", "#498663"),
            ("#17444d", "#2c7465"),
        )
    ):
        out.append(
            f'<g id="tree{k}"><path d="M-.95 .4L-1 -.4 -.54 -.94 .2 -1.08 .8 -.75 1 0 .71 .76 .12 1 -.54 .86Z" fill="#0b2832"/><path d="M-.95 .4L-1 -.4 -.54 -.94 .2 -1.08 .8 -.75 .52 .12 0 .59Z" fill="{mid}"/><path d="M-1 -.4L-.54 -.94 .2 -1.08 .52 -.62 -.27 -.22 -.82 .06Z" fill="{light}"/></g>'
        )
    out.extend(["</defs>", ground(), rect(-1000, -1000, 3000, 3000, "#172333")])
    add = out.append
    props = []

    def place(x, y, markup):
        props.append((project(x, y)[1], markup))

    def plant(x, y, r):
        add(dot(x + 3, y + 1, r + 1, "#03182499"))
        place(
            x + r * 0.6,
            y + r * 0.6,
            f'<use href="#tree{rng.randrange(4)}" transform="translate({pt(x, y, r * 1.28)}) scale({r})"/>',
        )

    def light(x, y):
        add(dot(x, y, 36, "url(#pool)"))
        place(
            x,
            y,
            f'<g transform="translate({pt(x, y)})">'
            + rect(-1.4, -17, 2.8, 17, "#0f1c29")
            + rect(-1, -17, 1, 17, "#728da8")
            + dot(0, -17, 11, "url(#warm)")
            + rect(-2.6, -19, 5.2, 3, "#fff4c1", 1)
            + "</g>",
        )

    for i in range(3):
        x = cols[i]
        w = cols[i + 1] - x
        for y in YS:
            add(street(x, y, w, 0))
        for j in range(3):
            y = rows[j]
            d = rows[j + 1] - y
            for pad, color in (
                (26, "#78889e"),
                (27.5, "#38485e"),
                (41, "#26374d"),
                (43, "#1b303e"),
            ):
                add(rect(x + pad, y + pad, w - pad * 2, d - pad * 2, color, 10))
            for k in range(45, w - 38, 16):
                for v in (y + 28, y + d - 41):
                    add(rect(x + k, v, 0.7, 13, "#28384b"))
            nx, ny = round((w - 94) / 112), round((d - 94) / 112)
            dx, dy = (w - 94) / nx, (d - 94) / ny
            for a in range(nx):
                for b in range(ny):
                    if i == j == 1 and a == 1:
                        continue
                    u, v = x + 52 + a * dx, y + 52 + b * dy
                    if abs(project(u, v)[0]) > 1030 or abs(project(u, v)[1]) > 770:
                        continue
                    bw, bd = (
                        round(dx * rng.uniform(0.62, 0.84)),
                        round(dy * rng.uniform(0.58, 0.82)),
                    )
                    h = round(
                        min(
                            120 if not i else 25 + a * dx,
                            120 if not j else 18 + b * dy * 0.76,
                            rng.uniform(29, 107),
                        )
                    )
                    if i == j == 1 and a == 2 and b == 1:
                        h = 33
                    if (i == j == 1 and a == 0 and b == 1) or (i != 1 and rng.random() < 0.12):
                        add(rect(u, v, dx - 12, dy - 14, "#202a3e", 5))
                        for k in range(6, int(dx) - 17, 17):
                            for r in (v + 5, v + dy - 45):
                                add(rect(u + k, r, 1, 26, "#65768f"))
                                if k < dx - 30 and rng.random() < 0.5:
                                    add(rect(u + k + 3, r + 2, 11, 22, "#6d7b8f", 2))
                                    add(rect(u + k + 4, r + 6, 9, 14, "#101d2f"))
                                    add(rect(u + k + 4, r + 9, 9, 8, "#55647c"))
                    else:
                        add(rect(u - 3, v - 3, bw + 6, bd + 6, "#03071b80"))
                        add(
                            f'<path fill="#05102488" d="M{u} {v}h{bw}l{h * 0.42} {bd - h * 0.16}L{u + bw} {v + bd}H{u}Z"/>'
                        )
                        place(u + bw, v + bd, building(u, v, bw, bd, h, rng))
                    for k in range(12, int(dx) - 5, 26):
                        plant(u + k - 5, v + dy - 11, rng.randint(6, 10))
                    for k in range(15, int(dy) - 26, 33):
                        plant(u + dx - 12, v + k - 5, rng.randint(7, 11))
            for side in (0, 1):
                for k in range(85, d - 53, 75):
                    light(x + (w - 32 if side else 32), y + k)
                for k in range(79, w - 52, 70):
                    light(x + k, y + (d - 32 if side else 32))
    for x in XS:
        for j in range(3):
            add(street(x, rows[j], rows[j + 1] - rows[j], 90))
    for x, y in NODES:
        add(dot(x, y, 86, "url(#cross)"))
    add('<g transform="translate(500 350)">')
    add(rect(-58, -121, 116, 242, "#1a4239", 9))
    for angle in (0, 45, 90, 135):
        r = 121 if angle == 90 else 58 if not angle else 78
        add(f'<g transform="rotate({angle})">' + rect(-r, -3, 2 * r, 6, "#53616a") + "</g>")
    for r, color in (
        (45, "#586571"),
        (39, "#344660"),
        (36, "#8da8bb"),
        (33, "#12566e"),
        (29, "#187896"),
        (34, "url(#water)"),
    ):
        add(dot(0, 0, r, color))
    for r in (9, 17, 25):
        add(f'<circle r="{r}" fill="none" stroke="#a1effecb"/>')
    for k in range(8):
        add(
            f'<g transform="rotate({45 * k})">'
            + dot(0, 34, 9, "url(#water)")
            + dot(0, 34, 1.6, "#c6ffff")
            + "</g>"
        )
    add("</g></g>")
    for k in range(-3, 4):
        add(
            f'<path d="M0 0 Q{k * 2} {-28 + abs(k) * 4} {k * 4} 0" fill="none" stroke="#d6ffffad" stroke-width="1.6"/>'
        )
    for a in (-1, 1):
        for b in (-1, 1):
            add(ground())
            for k in range(5):
                plant(500 + a * rng.randint(19, 44), 350 + b * (54 + k * 13), rng.randint(7, 13))
            light(500 + a * 34, 350 + b * 33)
            add("</g>")
    return "".join(out) + "".join(text for _, text in sorted(props)) + "</svg>"


COLORS = ("#e8edf7", "#4f9eff", "#f86058", "#ffb340", "#7fd1c7", "#8298c6", "#eeedcc", "#d26e52")
LIGHTS = {"G": "#39f49d", "Y": "#ffbf27", "R": "#ff5055"}
ORIENT = {"W": 0, "N": 90, "E": 180, "S": 270}


def origin(road):
    t = road.track
    return {
        "N": (XS[t] - 11, 0),
        "S": (XS[t] + 11, 700),
        "W": (0, YS[t] + 11),
        "E": (1000, YS[t] - 11),
    }[road.direction]


@lru_cache(maxsize=1)
def sprites():
    result = [
        "<defs>",
        glow("head", "#fffbc6", 0.64),
        glow("tail", "#ff2737", 0.66),
        glow("blue", "#459aff", 0.58),
    ]
    result.extend(glow(k, v, 0.8) for k, v in LIGHTS.items())
    for n, color in enumerate((*COLORS, "#f8faff")):
        parts = [
            f'<g id="car{n}">',
            rect(-12, -6.7, 24, 14.4, "#030c21bf", 3),
            dot(14, 0, 17, "url(#head)"),
            rect(-11, -6, 22, 12, color, 2.4),
            rect(-7, -5.8, 15, 11.6, "#112b46", 2),
            rect(-3.8, -4.8, 8.6, 9.6, color, 1.8),
            rect(-4, -5, 9, 1.3, "#ffffff82"),
        ]
        for side in (-4, 4):
            parts.extend(
                [
                    dot(-11, side, 7, "url(#tail)"),
                    rect(-11, side - 1.6, 2, 3.2, "#ff433f"),
                    rect(9, side - 1.6, 2.5, 3.2, "#ffffdb"),
                ]
            )
        if n == len(COLORS):
            parts.extend(
                [
                    rect(-10, -6, 14, 12, "#fcfdff"),
                    rect(-7, -1.3, 8, 2.6, "#ed444d"),
                    rect(-4.4, -4, 2.6, 8, "#ed444d"),
                    rect(3, -6, 2, 6, "#ff374c"),
                    rect(3, 0, 2, 6, "#1e75ff"),
                ]
            )
        result.append("".join(parts) + "</g>")
    return "".join(result) + "</defs>"


def traffic(world, selected=0, duration=0, fraction=0, *, inline=True):
    """Interpolate only the eleven positions already recorded by the solver."""
    out = [
        f'<svg class="traffic" viewBox="{VIEW}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">',
        sprites() if inline else "",
    ]
    add = out.append
    for road in {v.route for v in (*world.vehicles, *world.pending) if v.ambulance}:
        add(ground(*origin(road), rotation=ORIENT[road.direction]))
        add(
            f'<path d="M0 0H{road.length}" stroke="#2d9cff99" stroke-width="9"/><path d="M0 0H{road.length}" stroke="#c8f2ff" stroke-width="2" stroke-dasharray="9 9"/></g>'
        )
    if selected is not None:
        color = "#ff6478" if world.junctions[selected].c.fault else "#519fff"
        add(ground(*NODES[selected]))
        add(dot(0, 0, 74, "url(#blue)"))
        add(
            f'<rect x="-41" y="-41" width="82" height="82" fill="none" stroke="{color}" stroke-width="1.5"/>'
        )
        for k in range(4):
            add(
                f'<path transform="rotate({90 * k})" d="M-23 -41H-41V-23" fill="none" stroke="{color}" stroke-width="4"/>'
            )
        add("</g>")
    for v in world.vehicles + (world.exited if duration else ()):
        road = v.route
        add(ground(*origin(road), z=3, rotation=ORIENT[road.direction]))
        sprite = len(COLORS) if v.ambulance else v.id % len(COLORS)
        style = ""
        if duration and len(v.path) == 11 and v.pos != v.path[0]:
            path = ";".join(f"--p{k}:{p - 11:.2f}px" for k, p in enumerate(v.path))
            style = f' style="{path};animation:drive {duration:.4f}s linear {-duration * fraction:.4f}s both"'
        add(
            f'<g class="car" transform="translate({v.pos - 11:.2f} 0)"{style}><use href="#car{sprite}"/>'
        )
        if v.ambulance:
            add(dot(3, 0, 23, "url(#blue)" if world.tick % 2 else "url(#R)"))
            add(dot(3, 0, 2, "#c9eeff"))
        add("</g></g>")
    for j, (x, y) in zip(world.junctions, NODES, strict=True):
        for a, b in ((-35, -35), (35, 35), (35, -35), (-35, 35)):
            lamp = j.c.lamps[int(a != b)]
            add(f'<g transform="translate({pt(x + a, y + b, 15)})"><g class="signal">')
            add(rect(-1.6, 0, 3.2, 12, "#0b1727") + rect(-1, 0, 1, 11, "#6b85a3"))
            add(rect(-6.5, -7.5, 13, 15, "#0a1121", 3))
            add(
                dot(0, 0, 16, f"url(#{lamp})")
                + dot(0, 0, 4.9, LIGHTS[lamp])
                + dot(-1, -1.5, 1.6, "#ffffff70")
            )
            add("</g></g>")
    return "".join(out) + "</svg>"
