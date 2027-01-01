import type { Dir, Junction, Vehicle } from '../types'

export const LENGTH = 22
export const GAP = 30 // front bumper spacing, including the leading vehicle
export const STOP = 38
export const SUBSTEPS = 10
export const SPEED = 56
export const BRAKE = 36

export function approachSpeed(gap: number, leadingSpeed = 0) {
  return Math.sqrt(Math.max(0, leadingSpeed ** 2 + 2 * BRAKE * gap))
}

export function vertical(dir: Dir) {
  return dir === 'N' || dir === 'S'
}

export function trackOf(junction: number, dir: Dir, size: number) {
  return vertical(dir) ? junction % size : Math.floor(junction / size)
}

function laneId(dir: Dir, track: number) {
  return 'NSEW'.indexOf(dir) * 2 + track
}

export type Gate = { id: number; line: number; release: number; boundary: number }
export type Lane = {
  dir: Dir
  track: number
  axis: 'ns' | 'ew'
  length: number
  gates: Gate[]
  cars: Vehicle[]
}

export function roads(size: 1 | 2) {
  const nodes =
    size === 1
      ? [{ x: 500, y: 350 }]
      : [
          { x: 280, y: 180 },
          { x: 720, y: 180 },
          { x: 280, y: 520 },
          { x: 720, y: 520 },
        ]

  const lanes: Lane[] = []
  for (const dir of ['N', 'S', 'E', 'W'] as const) {
    const ns = vertical(dir)
    const length = ns ? 700 : 1000
    for (let track = 0; track < size; track++) {
      const gates: Gate[] = []
      for (const [id, node] of nodes.entries()) {
        if (trackOf(id, dir, size) !== track) continue
        const coord = ns ? node.y : node.x
        const center = dir === 'N' || dir === 'W' ? coord : length - coord
        gates.push({
          id,
          line: center - STOP,
          release: center + STOP + LENGTH,
          boundary: length + LENGTH,
        })
      }
      gates.sort((a, b) => a.line - b.line)
      for (let i = 0; i < gates.length - 1; i++) gates[i].boundary = gates[i + 1].line
      lanes[laneId(dir, track)] = { dir, track, axis: ns ? 'ns' : 'ew', length, gates, cars: [] }
    }
  }
  return {
    nodes,
    lanes: lanes.filter(Boolean),
    lane: (car: Pick<Vehicle, 'dir' | 'track'>) => lanes[laneId(car.dir, car.track)],
  }
}

export function occupied(pos: number, gate: Gate) {
  return pos > gate.line && pos <= gate.release
}

// Position is the front bumper, measured along the vehicle's entire route.
// Integrate front-to-back, clamping to both the braking envelope and a
// physical stop. A lamp change can require harder braking than usual.
function move(car: Vehicle, leader: Vehicle | undefined, stop: number) {
  const gapToCar = (leader?.pos ?? Infinity) - GAP - car.pos
  const gapToStop = stop - car.pos
  const freeSpeed =
    car.speed === 0 && gapToCar < 3
      ? 0
      : Math.min(
          car.kind === 'ambulance' ? SPEED + 10 : SPEED,
          car.speed + 20 / SUBSTEPS,
          approachSpeed(gapToStop),
          approachSpeed(gapToCar, leader?.speed),
        )
  const dx = Math.max(0, Math.min(freeSpeed / SUBSTEPS, gapToCar, gapToStop))
  car.speed = dx * SUBSTEPS
  car.pos += dx
  car.path.push(car.pos)
  if (dx === 0) car.wait = (Math.round(car.wait * SUBSTEPS) + 1) / SUBSTEPS
  return dx === 0
}

export function advance(lanes: Lane[], junctions: Junction[]) {
  let stoppedSubsteps = 0
  let violations = 0
  const occupiedBy: number[] = []
  const space: number[] = []
  for (let frame = 0; frame < SUBSTEPS; frame++) {
    occupiedBy.fill(0)
    for (const { axis, gates, cars } of lanes) {
      for (const gate of gates) space[gate.id] = gate.boundary
      let leader: Vehicle | undefined
      for (const car of cars) {
        const before = car.pos
        const gate = gates.find((g) => before <= g.line)
        let limit = Infinity
        if (
          gate &&
          (junctions[gate.id].control.lamps[axis] !== 'G' || space[gate.id] <= gate.release)
        ) {
          limit = gate.line
        }
        if (move(car, leader, limit)) stoppedSubsteps++
        if (leader && car.pos + GAP > leader.pos + 1e-8) violations++
        if (gate && car.pos > gate.line && junctions[gate.id].control.lamps[axis] !== 'G')
          violations++
        for (const g of gates) {
          if (car.pos <= g.line) continue
          // Reserve a whole parking slot beyond the crossing for each
          // admitted vehicle, including vehicles still inside the zone.
          if (occupied(car.pos, g)) {
            const mask = axis === 'ns' ? 1 : 2
            if (occupiedBy[g.id] && occupiedBy[g.id] !== mask) violations++
            occupiedBy[g.id] = mask
            space[g.id] -= GAP
          } else {
            space[g.id] = Math.min(space[g.id], car.pos - GAP)
          }
        }
        leader = car
      }
    }
  }
  return { stoppedSubsteps, violations }
}
