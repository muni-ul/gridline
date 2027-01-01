import { arrivalsAt, stream } from '../../scenarios'
import { initialController, evaluateController, reference } from '../controllers'
import type {
  Config,
  Definition,
  Dir,
  Inputs,
  Junction,
  LogEntry,
  Mode,
  Preset,
  ScenarioEvent,
  StepResult,
  Vehicle,
  World,
} from '../types'
import {
  advance,
  approachSpeed,
  GAP,
  LENGTH,
  occupied,
  roads,
  SPEED,
  SUBSTEPS,
  trackOf,
  vertical,
  type Lane,
} from './lanes'

const inputs = (tick: number): Inputs => ({
  ns: 0,
  ew: 0,
  nsSensor: false,
  ewSensor: false,
  nsEmergency: false,
  ewEmergency: false,
  clear: true,
  tick,
})

function createVehicle(world: World, dir: Dir, track: number, ambulance = false): Vehicle {
  world.metrics.arrivals++
  return {
    id: world.nextId++,
    dir,
    track,
    kind: ambulance ? 'ambulance' : 'car',
    pos: 0,
    speed: SPEED,
    spawnTick: world.tick,
    wait: 0,
    path: [0],
  }
}

// Sample exactly once, before registration. Inputs hold their sampled values
// while cars move. The live request list is released on actual rear clearance.
function sample(lanes: Lane[], junctions: Junction[]) {
  for (const lane of lanes) {
    for (const car of lane.cars) {
      for (const gate of lane.gates) {
        const input = junctions[gate.id].inputs
        if (car.pos <= gate.line) {
          if (car.speed === 0) input[lane.axis]++
          break
        }
        if (occupied(car.pos, gate)) input.clear = false
      }
    }
  }
  for (const { inputs, detector, requests } of junctions) {
    inputs.nsSensor = detector === 'normal' ? inputs.ns > 0 : detector === 'on'
    inputs.ewSensor = inputs.ew > 0
    inputs.nsEmergency = requests.some((r) => vertical(r.dir))
    inputs.ewEmergency = requests.some((r) => !vertical(r.dir))
  }
}

export function reset(
  preset: Preset = 'mixed',
  seed = 11,
  size: 1 | 2 = 2,
  mode: Mode = 'adaptive',
  definition: Definition = reference,
): World {
  const { nodes, lanes } = roads(size)
  const junctions: Junction[] = nodes.map((point, id) => ({
    id,
    ...point,
    control: initialController(definition, mode),
    inputs: inputs(0),
    detector: 'normal',
    requests: [],
  }))
  const world: World = {
    tick: 0,
    seed,
    preset,
    junctions,
    vehicles: [],
    pending: [],
    nextId: 1,
    mode,
    metrics: {
      arrivals: 0,
      admitted: 0,
      completed: 0,
      queued: 0,
      peak: 0,
      queueSum: 0,
      completedWait: 0,
      totalWait: 0,
      attempts: 0,
      violations: 0,
      emergencies: [],
    },
  }
  // A reproducible initial population occupies approaches only. It counts
  // toward arrivals and completions, without charging any pre-run waiting.
  if (preset === 'empty') return world
  const random = stream(seed, 0)
  for (const lane of lanes) {
    for (const gate of lane.gates) {
      if (size === 2 && random() < 0.23) continue
      const car = createVehicle(world, lane.dir, lane.track)
      const distance = random() < 0.35 ? 0 : 32 + Math.floor(random() * 84)
      car.pos = gate.line - distance
      car.speed = Math.min(SPEED, approachSpeed(distance))
      car.path = Array(SUBSTEPS + 1).fill(car.pos)
      lane.cars.push(car)
      world.vehicles.push(car)
      if (!car.speed) world.metrics.queued++
    }
  }
  world.metrics.admitted = world.vehicles.length
  sample(lanes, junctions)
  return world
}

function copyForStep(before: World): World {
  const tick = before.tick + 1
  return {
    ...before,
    tick,
    vehicles: [],
    exited: [],
    pending: before.pending.slice(),
    metrics: { ...before.metrics, emergencies: before.metrics.emergencies.map((e) => ({ ...e })) },
    junctions: before.junctions.map((j) => ({
      ...j,
      inputs: inputs(tick),
      requests: j.requests.slice(),
    })),
  }
}

export function step(
  before: World,
  events: readonly ScenarioEvent[] = [],
  config: Config = { definition: reference },
): StepResult {
  const size = before.junctions.length === 1 ? 1 : 2
  const { lane, lanes } = roads(size)
  const world = copyForStep(before)
  const { junctions, tick, metrics } = world
  const log: LogEntry[] = []
  const record = (junction: number, text: string) => log.push({ junction, text, tick })

  const demand = config.automatic === false ? [] : arrivalsAt(world.preset, world.seed, tick, size)
  const actions = events.filter((e) => e.tick === tick).sort((a, b) => a.sequence - b.sequence)
  for (const event of [...demand, ...actions]) {
    switch (event.kind) {
      case 'mode':
        world.mode = event.mode
        break
      case 'cancel':
        for (const j of junctions) {
          if (j.requests.some((r) => r.id === event.id))
            record(j.id, `Priority #${event.id} cancelled`)
          j.requests = j.requests.filter((r) => r.id !== event.id)
        }
        break
      case 'detector': {
        const j = junctions[event.junction]
        j.detector = event.detector
        record(
          j.id,
          event.detector === 'normal'
            ? 'NS detector restored'
            : `NS detector stuck ${event.detector}`,
        )
        break
      }
      case 'fault': {
        const j = junctions[event.junction]
        // An injected failure takes precedence over same-edge recovery.
        if (!j.inputs.injection || j.inputs.injection === 'recover')
          j.inputs.injection = event.injection
        break
      }
      case 'arrival': {
        const { dir, junction, count, ambulance } = event
        const track = trackOf(junction, dir, size)
        if (!Number.isSafeInteger(count) || count < 1 || count > 64)
          throw new RangeError('Arrival batch must contain 1–64 vehicles')
        for (let i = 0; i < count; i++) {
          const car = createVehicle(world, dir, track, ambulance)
          world.pending.push(car)
          if (ambulance) {
            metrics.emergencies.push({ id: car.id, spawn: tick, exit: null })
            for (const gate of lane(car).gates) {
              junctions[gate.id].requests.push({ id: car.id, dir })
              record(gate.id, `Ambulance #${car.id} from ${dir}`)
            }
          }
        }
        if (!ambulance && (count > 1 || actions.includes(event)))
          record(junction, `+${count} from ${dir}`)
        break
      }
    }
  }

  for (const car of before.vehicles) lane(car).cars.push({ ...car, path: [car.pos] })
  for (const route of lanes) route.cars.sort((a, b) => b.pos - a.pos)
  // FIFO per approach. Blocked entries remain visible as unadmitted demand.
  world.pending = world.pending.filter((car) => {
    const cars = lane(car).cars
    const tail = cars.at(-1)
    if (tail && tail.pos < GAP) return true
    const speed = tail ? Math.min(SPEED, approachSpeed(tail.pos - GAP, tail.speed)) : SPEED
    cars.push({ ...car, path: [0], speed })
    metrics.admitted++
    return false
  })

  sample(lanes, junctions)
  for (const j of junctions) {
    const prev = j.control
    const next = evaluateController(config.definition, { ...prev, mode: world.mode }, j.inputs)
    j.control = next
    if (next.raw.ns === 'G' && next.raw.ew === 'G' && !prev.fault) metrics.attempts++
    if (next.lamps.ns === 'G' && next.lamps.ew === 'G') metrics.violations++
    if (next.fault && !prev.fault) record(j.id, next.fault.reason)
    else if (prev.fault && !next.fault) record(j.id, 'Recovered to clearance')
    else if (next.phase !== prev.phase)
      record(j.id, `${config.definition.states[next.phase].name} · ${next.reason}`)
  }

  const result = advance(lanes, junctions)
  metrics.totalWait = (Math.round(metrics.totalWait * SUBSTEPS) + result.stoppedSubsteps) / SUBSTEPS
  metrics.violations += result.violations
  metrics.queued = 0
  for (const { cars, gates, length } of lanes) {
    for (const car of cars) {
      if (car.kind === 'ambulance') {
        for (const gate of gates) {
          const j = junctions[gate.id]
          if (car.pos > gate.release && j.requests.some((r) => r.id === car.id)) {
            j.requests = j.requests.filter((r) => r.id !== car.id)
            record(j.id, `Ambulance #${car.id} cleared`)
          }
        }
      }
      if (car.pos >= length + LENGTH) {
        world.exited?.push(car)
        metrics.completed++
        metrics.completedWait = Math.round((metrics.completedWait + car.wait) * SUBSTEPS) / SUBSTEPS
        if (car.kind === 'ambulance') {
          const trip = metrics.emergencies.find((e) => e.id === car.id)
          if (trip) trip.exit = tick
        }
      } else {
        world.vehicles.push(car)
        if (car.speed === 0) metrics.queued++
      }
    }
  }
  metrics.queueSum += metrics.queued
  metrics.peak = Math.max(metrics.peak, metrics.queued)
  return { world, events: log }
}

export function stats({ tick, metrics: m, pending }: World) {
  return {
    meanWait: m.completed ? m.completedWait / m.completed : null,
    throughput: tick ? (m.completed * 60) / tick : 0,
    meanQueue: tick ? m.queueSum / tick : 0,
    unfinished: m.arrivals - m.completed,
    pending: pending.length,
  }
}
