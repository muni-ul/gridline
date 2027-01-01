import { expect, it } from 'vitest'
import { reference } from '../src/engine/controllers'
import { reset, stats, step } from '../src/engine/network'
import { GAP, roads } from '../src/engine/network/lanes'
import { schedule } from '../src/scenarios'
import type { Action, ScenarioEvent, World } from '../src/engine/types'

function tick(world: World, ...actions: Action[]) {
  return step(
    world,
    actions.map((action, sequence) => ({
      ...action,
      tick: world.tick + 1,
      sequence,
    })),
  ).world
}

it('T01/T02: replays a frozen schedule in different frame groupings without mutating snapshots', () => {
  const first = reset('burst', 44)
  const copy = structuredClone(first)
  const events = Object.freeze(schedule('burst', 44, 120))
  function replay(group: number) {
    let w = reset('burst', 44)
    for (let frame = 0; frame < 120 / group; frame++) {
      for (let n = 0; n < group; n++) {
        w = step(w, events, { automatic: false, definition: reference }).world
      }
    }
    return w
  }
  let live = first
  for (let i = 0; i < 120; i++) live = step(live).world
  expect(first).toEqual(copy)
  expect(replay(1)).toEqual(live)
  expect(replay(4)).toEqual(live)
  expect(schedule('burst', 33, 120)).not.toEqual(events)
})

const priority: Action = { kind: 'arrival', dir: 'W', junction: 0, count: 1, ambulance: true }

it('T07: each request survives clearance, then releases only after the rear passes its junction', () => {
  let w = tick(tick(reset('empty', 11)), priority)
  expect(w.junctions.map((j) => j.requests.length)).toEqual([1, 1, 0, 0])
  const phases: number[] = []
  while (w.tick < 40 && w.vehicles.length) {
    const car = w.vehicles[0]
    phases.push(w.junctions[0].control.phase)
    for (const j of w.junctions.slice(0, 2)) {
      expect(j.requests.some((r) => r.id === car.id)).toBe(car.pos <= j.x + 38 + 22)
    }
    w = tick(w)
  }
  expect(phases.slice(0, 9)).toEqual([0, 0, 0, 0, 0, 1, 1, 2, 3])
  expect(w.metrics.completed).toBe(1)
  expect(w.metrics.emergencies).toEqual([{ id: 1, spawn: 2, exit: w.tick }])
  expect(w.junctions.flatMap((j) => j.requests)).toEqual([])
})

it('T07: explicit cancellation removes only the addressed reservation, preserving the trip', () => {
  const w = tick(tick(reset('empty'), priority, priority), { kind: 'cancel', id: 1 })
  expect(w.junctions[0].requests).toEqual([{ id: 2, dir: 'W' }])
  expect(w.junctions[1].requests).toEqual([{ id: 2, dir: 'W' }])
  expect(w.vehicles.map((v) => v.id)).toContain(1)
})

it.each(['illegal', 'conflict'] as const)(
  'T08: %s latches before motion until reset clearance',
  (injection) => {
    let w = tick(reset('empty', 11, 1), { kind: 'arrival', junction: 0, dir: 'N', count: 2 })
    const result = step(w, [{ kind: 'fault', junction: 0, injection, tick: 2, sequence: 0 }])
    expect(result.events[0].text).toBe(result.world.junctions[0].control.fault?.reason)
    w = result.world
    for (let n = 0; n < 20; n++) {
      w = tick(w)
      expect(w.junctions[0].control.fault?.tick).toBe(2)
      expect(w.junctions[0].control.lamps).toEqual({ ns: 'R', ew: 'R' })
      expect(w.vehicles.every((c) => c.pos <= 312)).toBe(true)
    }
    expect(w.metrics.attempts).toBe(injection === 'conflict' ? 1 : 0)
    expect(w.metrics.violations).toBe(0)
    w = tick(w, { kind: 'fault', junction: 0, injection: 'recover' })
    expect(w.junctions[0].control).toMatchObject({ fault: null, phase: 5, elapsed: 0 })
    expect(w.vehicles[0].pos).toBe(312)
    expect(tick(w).vehicles[0].pos).toBeGreaterThan(312)
  },
)

it('T08: detector degradation changes the sensed bit without falsifying the count', () => {
  const events: ScenarioEvent[] = [
    { kind: 'detector', junction: 0, detector: 'on', tick: 1, sequence: 2 },
    { kind: 'detector', junction: 0, detector: 'off', tick: 1, sequence: 1 },
  ]
  let w = step(reset('empty'), events).world
  expect(w.junctions[0].inputs).toMatchObject({ ns: 0, nsSensor: true })
  expect(w.junctions[0].control.fault).toBeNull()
  w = tick(w, { kind: 'detector', junction: 0, detector: 'normal' })
  expect(w.junctions[0].inputs.nsSensor).toBe(false)
})

it('T09: a blocked receiver creates upstream spillback without blocking the box', () => {
  let w = tick(
    reset('empty'),
    { kind: 'arrival', dir: 'N', junction: 2, count: 30 },
    { kind: 'fault', junction: 2, injection: 'illegal' },
  )
  for (let i = 0; i < 90; i++) w = tick(w)
  expect(w.pending.length).toBeGreaterThan(0)
  expect(w.junctions[0].control.lamps.ns).toBe('G')
  expect(w.vehicles.some((v) => v.pos === 142)).toBe(true)
  expect(w.vehicles.every((v) => v.pos <= 142 || (v.pos > 240 && v.pos <= 482))).toBe(true)
  expect(w.vehicles.filter((v) => v.pos > 240).length).toBe(9)
  expect(w.metrics.admitted + w.pending.length).toBe(30)
  w = tick(w, { kind: 'fault', junction: 2, injection: 'recover' })
  for (let i = 0; i < 90; i++) w = tick(w)
  expect(w.metrics.completed).toBe(30)
  expect(w.metrics.violations).toBe(0)
})

it.each(['fixed', 'adaptive'] as const)(
  'T09/T10: independently check %s traffic on all ten motion substeps for ten minutes',
  (mode) => {
    let w = reset('rush', 33, 2, mode)
    const { lane } = roads(2)
    for (let n = 0; n < 600; n++) {
      w = step(w).world
      const { metrics: m } = w
      expect(m.arrivals).toBe(m.admitted + w.pending.length)
      expect(m.admitted).toBe(m.completed + w.vehicles.length)
      const vehicles = w.vehicles.concat(w.exited ?? []).sort((a, b) => b.pos - a.pos)
      for (let frame = 1; frame <= 10; frame++) {
        const occupied = new Map<number, string>()
        const ahead = new Map<string, number>()
        for (const v of vehicles) {
          const { axis, gates } = lane(v)
          const key = v.dir + v.track
          const pos = v.path[frame],
            last = v.path[frame - 1]
          if (!(pos >= last && pos - last <= 6.601)) throw Error('Invalid displacement')
          if ((ahead.get(key) ?? Infinity) - pos < GAP - 1e-8)
            throw Error('Vehicle spacing violated')
          ahead.set(key, pos)
          for (const { line, release, id } of gates) {
            if (pos <= line || pos > release) continue
            if (last <= line && w.junctions[id].control.lamps[axis] !== 'G')
              throw Error('Invalid admission')
            if (occupied.has(id) && occupied.get(id) !== axis)
              throw Error('Cross-traffic in occupied zone')
            occupied.set(id, axis)
          }
        }
      }
    }
    expect(w.metrics.violations).toBe(0)
    expect(w.metrics.completed).toBeGreaterThan(0)
    expect(w.junctions.every((j) => !j.control.fault)).toBe(true)
  },
)

it('T11: one stationary car waits six green, two yellow and one all-red seconds', () => {
  let w = reset('empty', 11, 1)
  expect(stats(w)).toEqual({
    meanWait: null,
    throughput: 0,
    meanQueue: 0,
    unfinished: 0,
    pending: 0,
  })
  w.vehicles.push({
    id: 1,
    kind: 'car',
    dir: 'W',
    track: 0,
    pos: 462,
    path: [462],
    speed: 0,
    spawnTick: 0,
    wait: 0,
  })
  w.metrics.arrivals = w.metrics.admitted = 1
  w.nextId = 2
  for (let i = 0; i < 21; i++) w = tick(w)
  expect(w.metrics).toMatchObject({
    queued: 0,
    peak: 1,
    queueSum: 9,
    completed: 1,
    totalWait: 9,
    completedWait: 9,
  })
  expect(stats(w)).toEqual({
    meanWait: 9,
    throughput: 60 / 21,
    meanQueue: 9 / 21,
    unfinished: 0,
    pending: 0,
  })
})
