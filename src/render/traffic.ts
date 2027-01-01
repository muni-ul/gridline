import type { Dir, Junction, Lamp, Vehicle, World } from '../engine/types'
import { type Brush, box, dot, glow, ground, project, rounded } from './projection'

const paint = [
  '#e6f3ff',
  '#ffbe42',
  '#93a4bd',
  '#4a90ff',
  '#f1f5fa',
  '#fa665e',
  '#71cbb9',
  '#afc7ef',
  '#f19037',
]
const heading: Record<Dir, number> = {
  N: Math.PI / 2,
  S: -Math.PI / 2,
  W: 0,
  E: Math.PI,
}
const sprites = new Map<string, HTMLCanvasElement>()

function position(v: Vehicle, junctions: Junction[], pos: number) {
  const lane = junctions[0]
  const x = v.track ? junctions[junctions.length - 1].x : lane.x
  const y = v.track ? junctions[junctions.length - 1].y : lane.y
  switch (v.dir) {
    case 'N':
      return [x - 11, pos]
    case 'S':
      return [x + 11, 700 - pos]
    case 'W':
      return [pos, y + 11]
    case 'E':
      return [1000 - pos, y - 11]
  }
}

// Tiny pre-rasterized models avoid re-creating gradients for every vehicle on every frame.
function car(v: Vehicle) {
  const rescue = v.kind === 'ambulance'
  const color = rescue ? '#fffefe' : paint[(v.id * 7) % paint.length]
  const key = color + v.dir
  const cached = sprites.get(key)
  if (cached) return cached
  const sprite = document.createElement('canvas')
  sprite.width = 180
  sprite.height = 180
  const ctx = sprite.getContext('2d')!
  ctx.translate(90, 90)
  ctx.scale(3, 3)
  const r = heading[v.dir]
  const horizontal = v.dir === 'W' || v.dir === 'E'
  const w = horizontal ? 22 : 12,
    d = horizontal ? 12 : 22
  function deck(z: number) {
    ground(ctx, 500, 350, z, r)
  }
  deck(0)
  glow(ctx, 15, 0, 15, '#fff1c975')
  rounded(ctx, -12, -7, 25, 15, 3, '#040815b9')
  ctx.fillStyle = '#090f1a'
  for (const x of [-9, 5]) ctx.fillRect(x, -6.3, 4, 12.6)
  ctx.restore()
  box(ctx, 500 - w / 2, 350 - d / 2, w, d, 1, 3.7, color, color, color)
  const a = horizontal ? 14 : 10,
    b = horizontal ? 10 : 14
  box(ctx, 500 - a / 2, 350 - b / 2, a, b, 4.7, rescue ? 5 : 2.5, '#15253c', '#28354b', '#142134')
  deck(rescue ? 10 : 7.6)
  rounded(ctx, rescue ? -9 : -5, -5, rescue ? 13 : 8, 10, 1, color)
  ctx.fillStyle = '#ffffff66'
  ctx.fillRect(3, -4, 1, 8)
  ctx.fillStyle = '#addef177'
  ctx.fillRect(4, -4, 1, 8)
  if (rescue) {
    ctx.fillStyle = '#f12a41'
    ctx.fillRect(-7, -1.25, 7, 2.5)
    ctx.fillRect(-4.75, -3.5, 2.5, 7)
    ctx.fillRect(3, -5, 2, 5)
    ctx.fillStyle = '#2d7eff'
    ctx.fillRect(3, 0, 2, 5)
  }
  ctx.restore()
  deck(3.6)
  for (const y of [-4, 4]) {
    glow(ctx, -11, y, 6, '#ff2a24c9')
    glow(ctx, 11, y, 6, '#fff985ba')
    ctx.fillStyle = '#ff3732'
    ctx.fillRect(-12, y - 1.5, 2, 3)
    ctx.fillStyle = '#ffffdb'
    ctx.fillRect(10, y - 1.5, 2.5, 3)
  }
  ctx.restore()
  sprites.set(key, sprite)
  return sprite
}

function signal(ctx: Brush, x: number, y: number, lamp: Lamp, k: number) {
  const color = { R: '#ff4e50', G: '#39f49d', Y: '#ffbf27' }[lamp]
  const [x0, y0] = project(x, y)
  ctx.save()
  ctx.translate(x0, y0 - 11.5)
  const scale = Math.max(1, 0.87 / k)
  ctx.scale(scale, scale)
  const a = 0,
    b = 11.5
  ctx.fillStyle = '#09111f'
  ctx.fillRect(a - 1.7, b - 10, 3.4, 10)
  ctx.fillStyle = '#526580'
  ctx.fillRect(a - 1, b - 10, 0.9, 10)
  rounded(ctx, a - 6.5, b - 19, 13, 15, 3.4, '#060d1b')
  rounded(ctx, a - 5.7, b - 18, 11.4, 13, 3, '#1a273a')
  dot(ctx, a, b - 11.5, 5.5, '#030911')
  glow(ctx, a, b - 11.5, 15, color + 'a0')
  dot(ctx, a, b - 11.5, 4.5, color)
  dot(ctx, a - 1, b - 13, 1.5, '#ffffff55')
  ctx.restore()
}

function selection(ctx: Brush, j: Junction) {
  ground(ctx, j.x, j.y)
  const color = j.control.fault ? '#ff625e' : '#459aff'
  glow(ctx, 0, 0, 73, color + '6a')
  ctx.strokeStyle = color
  ctx.lineWidth = 1.1
  ctx.strokeRect(-41, -41, 82, 82)
  ctx.lineWidth = 4
  for (let k = 0; k < 4; k++) {
    ctx.rotate(Math.PI / 2)
    ctx.beginPath()
    ctx.moveTo(-23, -41)
    ctx.lineTo(-41, -41)
    ctx.lineTo(-41, -23)
    ctx.stroke()
  }
  ctx.restore()
}

export function traffic(
  ctx: Brush,
  world: World,
  selected: number,
  progress: number,
  scale: number,
) {
  const { junctions } = world
  const vehicles = world.exited?.length ? [...world.vehicles, ...world.exited] : world.vehicles
  for (const v of [...vehicles, ...world.pending]) {
    if (v.kind !== 'ambulance') continue
    const start = position(v, junctions, 0),
      end = position(v, junctions, v.dir === 'W' || v.dir === 'E' ? 1000 : 700)
    ground(ctx)
    ctx.lineWidth = 7
    ctx.strokeStyle = '#2d9cff88'
    ctx.beginPath()
    ctx.moveTo(start[0], start[1])
    ctx.lineTo(end[0], end[1])
    ctx.stroke()
    ctx.strokeStyle = '#b7e9ff'
    ctx.lineWidth = 2
    ctx.setLineDash([9, 9])
    ctx.stroke()
    ctx.restore()
  }
  if (junctions[selected]) selection(ctx, junctions[selected])
  const step = Math.min(9, Math.floor(progress * 10))
  for (const v of vehicles) {
    const f = progress * 10 - step
    const pos = v.path.length === 11 ? v.path[step] + (v.path[step + 1] - v.path[step]) * f : v.pos
    const length = v.dir === 'N' || v.dir === 'S' ? 700 : 1000
    const [x, y] = position(v, junctions, pos - 11)
    const [a, b] = project(x, y)
    ctx.globalAlpha = Math.max(0, Math.min(1, pos / 18, (length + 22 - pos) / 22))
    ctx.drawImage(car(v), a - 30, b - 30, 60, 60)
    if (v.kind === 'ambulance') {
      const color = (world.tick + progress) % 2 > 1 ? '#ff394c' : '#2d99ff'
      glow(ctx, a, b - 7, 22, color + 'cc')
      dot(ctx, a, b - 8, 2.6, color)
    }
  }
  ctx.globalAlpha = 1
  for (const { x, y, control } of junctions) {
    signal(ctx, x - 35, y - 35, control.lamps.ns, scale)
    signal(ctx, x + 35, y + 35, control.lamps.ns, scale)
    signal(ctx, x + 35, y - 35, control.lamps.ew, scale)
    signal(ctx, x - 35, y + 35, control.lamps.ew, scale)
  }
}
