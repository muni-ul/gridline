import type { Junction } from '../engine/types'
import { type Brush, ground, glow, polygon, rounded } from './projection'

function block(ctx: Brush, x: number, y: number, w: number, h: number) {
  // Exposed curb, paving and a dark inset for the plots.
  rounded(ctx, x, y + 2, w, h, 12, '#070e1c')
  rounded(ctx, x, y, w, h, 12, '#6d7f94')
  rounded(ctx, x + 1.4, y + 1.4, w - 2.8, h - 2.8, 11, '#34445b')
  ctx.fillStyle = '#263549'
  for (let i = 19; i < w - 12; i += 16) {
    ctx.fillRect(x + i, y + 2, 0.7, 19)
    ctx.fillRect(x + i, y + h - 21, 0.7, 19)
  }
  for (let i = 19; i < h - 12; i += 16) {
    ctx.fillRect(x + 2, y + i, 19, 0.7)
    ctx.fillRect(x + w - 21, y + i, 19, 0.7)
  }
  rounded(ctx, x + 15, y + 15, w - 30, h - 30, 8, '#263951')
  rounded(ctx, x + 17, y + 17, w - 34, h - 34, 7, '#172b3a')
}

function lane(ctx: Brush, x: number, y: number, length: number, horizontal: boolean) {
  ctx.save()
  ctx.translate(x, y)
  if (!horizontal) ctx.rotate(Math.PI / 2)
  ctx.fillStyle = '#526072'
  ctx.fillRect(35, -23, length - 70, 1)
  ctx.fillRect(35, 22, length - 70, 1)
  ctx.fillStyle = '#cfab63'
  ctx.fillRect(39, -1.55, length - 78, 1)
  ctx.fillRect(39, 0.55, length - 78, 1)
  for (let k = 0; k < 2; k++) {
    ctx.fillStyle = '#dee4e9'
    ctx.fillRect(37.2, -22, 1.7, 21)
    for (let i = -21; i < 22; i += 6.4) ctx.fillRect(27, i, 8, 3.6)
    for (let i = 60; i < length - 54; i += 92) {
      const p = i + 4
      polygon(ctx, '#aab6c5', [
        [p - 11, -11.5],
        [p - 3, -16],
        [p - 4, -13],
        [p + 7, -13],
        [p + 7, -10],
        [p - 4, -10],
        [p - 3, -7],
      ])
      ctx.fillStyle = '#a2acbf'
      ctx.fillRect(i + 27, -0.52, 9, 1.04)
    }
    ctx.translate(length, 0)
    ctx.rotate(Math.PI)
  }
  ctx.restore()
}

export function streets(ctx: Brush, junctions: Junction[]) {
  const xs = [...new Set(junctions.map((j) => j.x))],
    ys = [...new Set(junctions.map((j) => j.y))]
  const cols = [xs[0] - 610, ...xs, xs[xs.length - 1] + 610],
    rows = [ys[0] - 610, ...ys, ys[ys.length - 1] + 610]
  ground(ctx)
  ctx.fillStyle = '#172231'
  ctx.fillRect(-1000, -1000, 3000, 3000)
  for (let i = 0; i < cols.length - 1; i++) {
    for (let j = 0; j < rows.length - 1; j++) {
      block(ctx, cols[i] + 26, rows[j] + 26, cols[i + 1] - cols[i] - 52, rows[j + 1] - rows[j] - 52)
    }
    for (const y of ys) lane(ctx, cols[i], y, cols[i + 1] - cols[i], true)
  }
  for (let j = 0; j < rows.length - 1; j++) {
    for (const x of xs) lane(ctx, x, rows[j], rows[j + 1] - rows[j], false)
  }
  for (const { x, y } of junctions) {
    glow(ctx, x, y, 86, '#86bcff24')
    ctx.save()
    ctx.translate(x, y)
    for (let i = 0; i < 4; i++) {
      ctx.fillStyle = '#bb904f'
      for (let k = 0; k < 3; k++) ctx.fillRect(31 + k * 1.9, 29, 1, 3)
      ctx.rotate(Math.PI / 2)
    }
    ctx.restore()
  }
  ctx.restore()
  return { cols, rows }
}
