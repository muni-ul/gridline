export type Brush = CanvasRenderingContext2D
export type Point = [number, number]

// Orthographic camera. Every unit on the ground uses the engine's distance scale.
const angle = (31 * Math.PI) / 180
const c = Math.cos(angle),
  s = Math.sin(angle)
const tilt = 0.67,
  lift = Math.sqrt(1 - tilt * tilt)

export function project(x: number, y: number, z = 0): Point {
  x -= 500
  y -= 350
  return [x * c - y * s, (x * s + y * c) * tilt - z * lift]
}

export function ground(ctx: Brush, x = 0, y = 0, z = 0, rotation = 0) {
  ctx.save()
  ctx.translate(...project(x, y, z))
  ctx.transform(c, s * tilt, -s, c * tilt, 0, 0)
  if (rotation) ctx.rotate(rotation)
}

export function polygon(ctx: Brush, fill: string, points: Point[], edge?: string) {
  ctx.fillStyle = fill
  ctx.beginPath()
  ctx.moveTo(...points[0])
  for (let i = 1; i < points.length; i++) ctx.lineTo(...points[i])
  ctx.closePath()
  ctx.fill()
  if (edge) {
    ctx.strokeStyle = edge
    ctx.lineWidth = 0.65
    ctx.stroke()
  }
}

export function box(
  ctx: Brush,
  x: number,
  y: number,
  w: number,
  d: number,
  z: number,
  h: number,
  roof: string,
  west: string,
  east: string,
  edge?: string,
) {
  const l = project(x, y + d, z),
    m = project(x + w, y + d, z),
    r = project(x + w, y, z)
  const topL = project(x, y + d, z + h),
    topM = project(x + w, y + d, z + h),
    topR = project(x + w, y, z + h)
  polygon(ctx, west, [l, m, topM, topL], west)
  polygon(ctx, east, [m, r, topR, topM], east)
  polygon(ctx, roof, [project(x, y, z + h), topL, topM, topR], edge)
}

// Work in local facade coordinates (distance along wall, height from street).
export function facade(ctx: Brush, x: number, y: number, east: boolean) {
  ctx.save()
  ctx.translate(...project(x, y))
  ctx.transform(east ? -s : c, (east ? c : s) * tilt, 0, -lift, 0, 0)
}

export function glow(ctx: Brush, x: number, y: number, r: number, color: string) {
  const g = ctx.createRadialGradient(x, y, 0, x, y, r)
  g.addColorStop(0, color)
  g.addColorStop(1, color.slice(0, 7) + '00')
  ctx.fillStyle = g
  ctx.fillRect(x - r, y - r, r * 2, r * 2)
}

export function dot(ctx: Brush, x: number, y: number, radius: number, color: string) {
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.arc(x, y, radius, 0, Math.PI * 2)
  ctx.fill()
}

export function rounded(
  ctx: Brush,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
  color: string,
) {
  ctx.fillStyle = color
  ctx.beginPath()
  ctx.roundRect(x, y, w, h, r)
  ctx.fill()
}
