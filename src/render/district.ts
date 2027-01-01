import type { Junction } from '../engine/types'
import { building, shadow, randomStream } from './buildings'
import { type Brush, box, dot, glow, ground, polygon, project, rounded } from './projection'
import { streets } from './streets'

type Plot = { x: number; y: number; w: number; d: number }
type Place = (x: number, y: number, draw: () => void) => void

function tree(ctx: Brush, x: number, y: number, r: number, variant: number) {
  const [a, b] = project(x, y, r * 1.26)
  ctx.fillStyle = '#0f181f'
  ctx.fillRect(a - 1.1, b, 2.2, r)
  const [shade, mid, light] = [
    ['#0a2730', '#176049', '#318466'],
    ['#102631', '#195246', '#2c7464'],
    ['#0c2731', '#1a5242', '#44835b'],
    ['#0d2230', '#16404a', '#24675f'],
  ][variant]
  ctx.save()
  ctx.translate(a, b)
  ctx.scale(r, r)
  polygon(ctx, shade, [
    [-0.9, 0.42],
    [-1, -0.4],
    [-0.54, -0.94],
    [0.2, -1.08],
    [0.8, -0.75],
    [1, 0],
    [0.71, 0.76],
    [0.12, 1],
    [-0.54, 0.86],
  ])
  polygon(ctx, mid, [
    [-0.9, 0.42],
    [-1, -0.4],
    [-0.54, -0.94],
    [0.2, -1.08],
    [0.8, -0.75],
    [0.52, 0.12],
    [0, 0.59],
  ])
  polygon(ctx, light, [
    [-1, -0.4],
    [-0.54, -0.94],
    [0.2, -1.08],
    [0.52, -0.62],
    [-0.27, -0.22],
    [-0.82, 0.06],
  ])
  polygon(ctx, '#131d3a28', [
    [0, 0.59],
    [0.51, -0.6],
    [0.82, -0.74],
    [0.52, 0.12],
  ])
  ctx.restore()
}

function streetlight(ctx: Brush, x: number, y: number) {
  const [a, b] = project(x, y)
  ctx.fillStyle = '#101d2a'
  ctx.fillRect(a - 1.4, b - 17, 2.8, 17)
  ctx.fillStyle = '#71859f'
  ctx.fillRect(a - 1.4, b - 17, 1, 17)
  glow(ctx, a, b - 17, 10, '#ffbc6cbb')
  rounded(ctx, a - 2.6, b - 19, 5.2, 3, 1, '#fff6c4')
}

function plaza(ctx: Brush, { x, y, w, d }: Plot) {
  const cx = x + w / 2,
    cy = y + d / 2
  ground(ctx, cx, cy)
  rounded(ctx, -w / 2, -d / 2, w, d, 9, '#234938')
  rounded(ctx, -w / 2 + 3, -d / 2 + 3, w - 6, d - 6, 8, '#193e36')
  ctx.fillStyle = '#4c5964'
  ctx.fillRect(-w / 2, -4, w, 8)
  ctx.fillRect(-4, -d / 2, 8, d)
  ctx.rotate(Math.PI / 4)
  ctx.fillRect(-w * 0.64, -3, w * 1.28, 6)
  ctx.fillRect(-3, -w * 0.64, 6, w * 1.28)
  ctx.rotate(-Math.PI / 4)
  dot(ctx, 0, 0, 45, '#52616b')
  dot(ctx, 0, 0, 39, '#304258')
  dot(ctx, 0, 0, 36, '#778fa7')
  dot(ctx, 0, 0, 33, '#135574')
  dot(ctx, 0, 0, 29, '#187896')
  glow(ctx, 0, 0, 34, '#7de9fcbd')
  for (const r of [9, 17, 25]) {
    ctx.lineWidth = 1
    ctx.strokeStyle = '#a1effece'
    ctx.beginPath()
    ctx.arc(0, 0, r, 0, Math.PI * 2)
    ctx.stroke()
  }
  for (let i = 0; i < 8; i++) {
    ctx.rotate(Math.PI / 4)
    dot(ctx, 0, 34, 1.6, '#beffff')
    glow(ctx, 0, 34, 10, '#68faff77')
  }
  ctx.restore()
  for (let j = -3; j <= 3; j++) {
    const [a, b] = project(cx, cy)
    ctx.beginPath()
    ctx.moveTo(a, b)
    ctx.quadraticCurveTo(a + j * 2, b - 28 + Math.abs(j) * 4, a + j * 4, b)
    ctx.strokeStyle = '#c6fbffab'
    ctx.lineWidth = 1.7
    ctx.stroke()
  }
}

function parking(
  ctx: Brush,
  x: number,
  y: number,
  w: number,
  d: number,
  seed: number,
  place: Place,
) {
  ground(ctx, x, y)
  rounded(ctx, 0, 0, w, d, 5, '#1e2a3d')
  ctx.fillStyle = '#75839a'
  for (let i = 6; i < w - 5; i += 17) {
    ctx.fillRect(i, 5, 0.9, 26)
    ctx.fillRect(i, d - 31, 0.9, 26)
  }
  ctx.restore()
  const rnd = randomStream(seed)
  for (let i = 9; i < w - 19; i += 17)
    for (const k of [7, d - 29]) {
      if (rnd() < 0.45) continue
      const shade = ['#6c7d95', '#53637b', '#56688d', '#8a7965'][Math.floor(rnd() * 4)]
      place(x + i + 11, y + k + 22, () => {
        box(ctx, x + i, y + k, 11, 22, 0, 3, shade, '#293348', '#091622')
        box(ctx, x + i + 0.8, y + k + 4, 9.5, 14, 3, 3, '#112134', '#0e1c2a', '#0d1825')
        ground(ctx, x + i, y + k, 6.3)
        ctx.fillStyle = shade
        ctx.fillRect(1, 7, 9, 8)
        ctx.restore()
      })
    }
}

// The road centres are the only layout inputs. Plots grow away from each curb.
function plots(start: number, end: number, first: boolean, last: boolean) {
  const inner = end - start - 94
  const count = Math.round(inner / 112)
  const size = inner / count
  return Array.from({ length: count }, (_, i) => ({
    start: start + 47 + i * size,
    size,
    // Height budget keeps each roof behind the active lane on its far side.
    height: first ? 120 : 18 + i * size * 0.76,
    outer: first || last,
  }))
}

export function district(ctx: Brush, junctions: Junction[]) {
  const { cols, rows } = streets(ctx, junctions)
  const objects: { z: number; draw: () => void }[] = []
  const place: Place = (x, y, draw) => objects.push({ z: project(x, y)[1], draw })
  const rnd = randomStream(9877)
  const plant = (x: number, y: number, r: number) => {
    const v = Math.floor(rnd() * 4)
    ground(ctx, x, y)
    dot(ctx, 2, 1, r * 1.16, '#04142188')
    ctx.restore()
    place(x + r * 0.6, y + r * 0.6, () => tree(ctx, x, y, r, v))
  }
  const light = (x: number, y: number) => {
    ground(ctx, x, y)
    glow(ctx, 0, 0, 35, '#ffb96239')
    ctx.restore()
    place(x, y, () => streetlight(ctx, x, y))
  }
  for (let i = 0; i < cols.length - 1; i++) {
    const xs = plots(cols[i], cols[i + 1], i === 0, i === cols.length - 2)
    for (let j = 0; j < rows.length - 1; j++) {
      const ys = plots(rows[j], rows[j + 1], j === 0, j === rows.length - 2)
      const middle = !(xs[0].outer || ys[0].outer)
      for (const X of xs)
        for (const Y of ys) {
          if (middle && X === xs[1]) continue
          const x = X.start + 5,
            y = Y.start + 5
          const w = Math.round(X.size * (0.62 + rnd() * 0.23))
          const d = Math.round(Y.size * (0.58 + rnd() * 0.25))
          const h = Math.round(Math.min(X.height * 1.55, Y.height, 24 + rnd() * 89))
          const seed = Math.floor(rnd() * 100000)
          if ((!middle && seed % 8 === 1) || (middle && X === xs[0] && Y === ys[1])) {
            parking(ctx, x, y, X.size - 12, Y.size - 14, seed, place)
          } else {
            shadow(ctx, x, y, w, d, h)
            place(x + w, y + d, () => building(ctx, x, y, w, d, h, seed))
          }
          for (let a = 12; a < X.size - 5; a += 26)
            plant(X.start + a, Y.start + Y.size - 6, 6 + rnd() * 4)
          for (let a = 15; a < Y.size - 26; a += 33)
            plant(X.start + X.size - 7, Y.start + a, 7 + rnd() * 4)
        }
      if (middle) {
        const { start: x, size: w } = xs[1],
          y = ys[0].start,
          d = ys.length * ys[0].size - 6
        plaza(ctx, { x, y, w, d })
        for (const a of [-1, 1])
          for (const b of [-1, 1]) {
            const cx = x + w / 2,
              cy = y + d / 2
            for (let k = 0; k < 5; k++) {
              plant(cx + a * (16 + rnd() * (w / 2 - 25)), cy + b * (54 + k * 13), 7 + rnd() * 6)
            }
            light(cx + a * 34, cy + b * 33)
            place(cx + a * 26, cy + b * 57, () =>
              box(ctx, cx + a * 26 - 8, cy + b * 57, 16, 4, 0, 3, '#a28166', '#603c32', '#38241e'),
            )
          }
      }
      // Boulevard lighting and street trees.
      for (const side of [0, 1]) {
        const x = side ? cols[i + 1] - 32 : cols[i] + 32,
          y = side ? rows[j + 1] - 32 : rows[j] + 32
        for (let a = 85; a <= rows[j + 1] - rows[j] - 54; a += 75) light(x, rows[j] + a)
        for (let b = 79; b <= cols[i + 1] - cols[i] - 53; b += 70) light(cols[i] + b, y)
      }
    }
  }
  objects.sort((a, b) => a.z - b.z).forEach((o) => o.draw())
}
