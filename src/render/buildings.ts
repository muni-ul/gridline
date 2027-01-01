import { box, dot, facade, ground, glow, project, type Brush } from './projection'

const finishes = [
  // roof, west and east wall, window mullions, accent and window lights
  ['#4c6687', '#2b435e', '#182e46', '#091729', '#8ec4ff', '#7ebdff', '#b1d6fc'],
  ['#535c76', '#333b55', '#181f37', '#101a2a', '#eda95d', '#ffbf73', '#ffdb9b'],
  ['#46677b', '#264458', '#132838', '#081822', '#5bc7cf', '#88d8dc', '#ffe1a1'],
  ['#5f697e', '#444e65', '#222e43', '#121a2a', '#ece2c8', '#ffd28a', '#c1dfff'],
  ['#3a4b64', '#203148', '#131c2e', '#0b1520', '#689bff', '#7cafff', '#f5b984'],
]

export function randomStream(seed: number) {
  let state = seed >>> 0
  return () => {
    state = (Math.imul(state, 1664525) + 1013904223) >>> 0
    return state / 4294967296
  }
}

export function shadow(ctx: Brush, x: number, y: number, w: number, d: number, h: number) {
  ground(ctx, x, y)
  ctx.fillStyle = '#050c1a88'
  ctx.beginPath()
  ctx.moveTo(0, 0)
  ctx.lineTo(w, 0)
  ctx.lineTo(w + h * 0.42, d - h * 0.16)
  ctx.lineTo(w, d + 1)
  ctx.lineTo(0, d)
  ctx.fill()
  ctx.fillStyle = '#02071488'
  ctx.fillRect(-3, -3, w + 6, d + 6)
  ctx.restore()
}

export function building(
  ctx: Brush,
  x: number,
  y: number,
  w: number,
  d: number,
  h: number,
  seed: number,
) {
  const rnd = randomStream(seed + 17)
  const [roof, west, east, mullion, accent, light, bright] =
    finishes[Math.floor(rnd() * finishes.length)]
  const glass = rnd() < 0.33
  const neon = h > 35 && rnd() < 0.35
  const style = seed % 5
  const floors = Math.max(1, Math.round(h / 11))
  const pitch = (h - 2) / floors
  box(ctx, x, y, w, d, 0, h, roof, west, east, '#8ba7c655')
  for (const side of [false, true]) {
    const width = side ? d : w
    const cols = Math.max(2, Math.round(width / (glass ? 8.5 : 10.5)))
    const colW = (width - 6) / cols
    facade(ctx, x + (side ? w : 0), y + (side ? 0 : d), side)
    ctx.fillStyle = '#091223aa'
    ctx.fillRect(0, 0, width, 2.5)
    for (let f = 0; f < floors; f++) {
      const base = f * pitch + 2
      const windowH = pitch * (glass ? 0.77 : 0.56)
      const occupancy = rnd() < 0.25 ? 0.67 : 0.3
      const tint = rnd() < 0.3 ? bright : light
      if (glass) {
        ctx.fillStyle = mullion
        ctx.fillRect(1, base, width - 2, windowH + 1)
      }
      for (let i = 0; i < cols; i++) {
        const a = 3 + i * colW
        const b = colW * (glass ? 0.86 : 0.64)
        const on = rnd() < occupancy
        const color = rnd() > 0.6 ? tint : light
        ctx.fillStyle = mullion
        ctx.fillRect(a - 0.5, base - 0.5, b + 1, windowH + 1)
        ctx.fillStyle = on
          ? color + ['9f', 'de', 'ee', 'b0'][Math.floor(rnd() * 4)]
          : side
            ? '#14283c'
            : '#213a55'
        ctx.fillRect(a, base, b, windowH)
        if (on) {
          ctx.fillStyle = color + '44'
          ctx.fillRect(a - 1, base - 1, b + 2, windowH + 2)
          ctx.fillStyle = bright
          ctx.fillRect(a, base + windowH - 1, b, 1)
        }
        if (glass || i % 2 === 0) {
          ctx.fillStyle = '#142637aa'
          ctx.fillRect(a + b / 2, base, 0.8, windowH)
        }
      }
      ctx.fillStyle = side ? '#0e142866' : '#7fa2cb55'
      ctx.fillRect(0, base + pitch - 1, width, 0.9)
    }
    if (style === 2 && h > 26) {
      for (let k = 1; k < cols; k += 2) {
        ctx.fillStyle = side ? '#172333' : '#344d70'
        ctx.fillRect(1 + k * colW, 0, 3, h)
        ctx.fillStyle = '#91a7c5'
        ctx.fillRect(1 + k * colW, 0, 0.8, h)
      }
    }
    if (neon || (h < 30 && glass)) {
      ctx.fillStyle = accent
      ctx.fillRect(0, h - 2, width, 1.7)
      ctx.fillStyle = accent + '33'
      ctx.fillRect(0, h - 4, width, 5)
    }
    ctx.restore()
  }
  // Recessed roof membrane, stairwell, air handlers and antenna.
  ground(ctx, x, y, h)
  ctx.fillStyle = '#101b3266'
  ctx.fillRect(3, 3, w - 6, d - 6)
  ctx.fillStyle = '#101b3266'
  ctx.fillRect(3, 3, w - 6, 1)
  ctx.fillRect(3, 3, 1, d - 6)
  if (style === 0 || style === 2) {
    const width = (w - 17) / 3
    const depth = (d - 21) / 3
    for (let a = 0; a < 3; a++)
      for (let b = 0; b < 3; b++) {
        const u = 6 + a * (width + 2),
          v = 6 + b * (depth + 4)
        ctx.fillStyle = '#0b112a'
        ctx.fillRect(u, v + 1, width, depth + 2)
        ctx.fillStyle = '#506d93'
        ctx.fillRect(u, v, width, depth)
        const glass = ctx.createLinearGradient(u, v, u + width, v + depth)
        glass.addColorStop(0, '#2c4d75')
        glass.addColorStop(1, '#142646')
        ctx.fillStyle = glass
        for (let i = 0; i < 4; i++)
          ctx.fillRect(u + 0.6 + i * width * 0.25, v + 0.6, width * 0.25 - 0.8, depth - 1.2)
      }
    ctx.restore()
    return
  }
  if (style === 3) {
    // Two-tier rooftop with a perimeter light strip.
    ctx.restore()
    const aw = w * 0.72,
      ad = d * 0.68
    const u = x + (w - aw) / 2,
      v = y + (d - ad) / 2
    box(ctx, u, v, aw, ad, h, 6, roof, west, east, '#7da5c477')
    box(ctx, u, v, aw, ad, h + 5, 1, roof, accent, accent)
    ground(ctx, u, v, h + 6)
    ctx.fillStyle = '#192940'
    ctx.fillRect(4, 4, aw - 8, ad - 8)
    ctx.fillStyle = accent + 'aa'
    for (let i = 0; i < 4; i++) {
      ctx.fillRect(6 + i * (aw - 12) * 0.25, 6, (aw - 12) * 0.25 - 2, ad - 12)
    }
    ctx.restore()
    return
  }
  ctx.fillRect(w * 0.15, d * 0.18, w * 0.36, d * 0.33)
  for (let i = 0; i < 3; i++) {
    ctx.fillStyle = '#73869e66'
    ctx.fillRect(w * 0.5, d * 0.72 + i * 2, w * 0.25, 0.7)
  }
  ctx.restore()
  box(ctx, x + w * 0.14, y + d * 0.2, w * 0.3, d * 0.23, h, 6, roof, west, east, '#8ba7c644')
  if (style === 1) {
    box(ctx, x + w * 0.13, y + d * 0.61, w * 0.44, d * 0.2, h, 4, '#225643', west, east)
    for (let i = 0; i < 3; i++) {
      const [a, b] = project(x + w * (0.21 + 0.13 * i), y + d * 0.71, h + 7)
      dot(ctx, a, b, 5, '#0d292b')
      dot(ctx, a - 1, b - 1, 3.9, '#296652')
      dot(ctx, a - 2, b - 2.7, 2, '#458c71')
    }
  }
  const count = Math.min(3, Math.floor(d / 22))
  for (let i = 0; i < count; i++) {
    const a = x + w * 0.66,
      b = y + d * 0.19 + i * 10
    box(ctx, a, b, 10, 8, h, 3, '#657892', '#283950', '#182942')
    ground(ctx, a, b, h + 3.25)
    dot(ctx, 5, 4, 3, '#243349')
    dot(ctx, 5, 4, 1, '#77859b')
    ctx.restore()
  }
  if (h > 67 && rnd() < 0.62) {
    const [a, b] = project(x + w * 0.3, y + d * 0.35, h + 6)
    ctx.fillStyle = '#b1b9c5'
    ctx.fillRect(a, b - 17, 1, 17)
    ctx.fillStyle = '#172339'
    ctx.fillRect(a - 1, b - 8, 3, 8)
    glow(ctx, a, b - 17, 7, '#ff4344bc')
    dot(ctx, a, b - 17, 1.4, '#ff7462')
  }
}
