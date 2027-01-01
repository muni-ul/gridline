import type {
  Junction,
  LogEntry,
  World,
  ScenarioEvent,
  Action,
  Definition,
  Preset,
  Mode,
} from '../engine/types'
import { reference } from '../engine/controllers'
import { reset, step } from '../engine/network'

export const size: 1 | 2 = 1
export const seed = 11
export const label = (id: number) => 'J-' + String(id + 1).padStart(2, '0')
export const clock = (tick: number) =>
  [Math.floor(tick / 3600), Math.floor(tick / 60) % 60, tick % 60]
    .map((n) => String(n).padStart(2, '0'))
    .join(':')
export type Sample = { tick: number; junctions: Junction[] }
export interface Session {
  world: World
  trace: Sample[]
  log: LogEntry[]
  pending: ScenarioEvent[]
  definition: Definition
}
export const presets: Record<Preset, string> = {
  mixed: 'Mixed traffic',
  rush: 'Rush hour',
  emergency: 'Emergency',
  fault: 'Safety fault',
  burst: 'Traffic bursts',
  empty: 'Empty roads',
}

export function restart(
  preset: Preset = 'mixed',
  mode: Mode = 'adaptive',
  definition: Definition = reference,
): Session {
  const world = reset(preset, seed, size, mode, definition)
  return {
    definition,
    world,
    trace: [{ tick: 0, junctions: world.junctions }],
    log: [{ tick: 0, junction: 0, text: 'Reset to all red' }],
    pending: [],
  }
}

export function enqueue(s: Session, action: Action): Session {
  return {
    ...s,
    pending: [
      ...s.pending,
      { ...action, tick: s.world.tick + 1, sequence: 1000 + s.pending.length },
    ],
  }
}

export function advance(s: Session): Session {
  const { world, events } = step(s.world, s.pending, { definition: s.definition })
  return {
    ...s,
    world,
    pending: [],
    trace: [...s.trace.slice(-599), { tick: world.tick, junctions: world.junctions }],
    log: [...events.slice().reverse(), ...s.log].slice(0, 150),
  }
}

export function liveStart() {
  let s = restart()
  for (let i = 0; i < 28; i++) s = advance(s)
  return s
}

export function accumulate(remainder: number, elapsedMs: number, speed: number) {
  const time = remainder + elapsedMs * speed
  const ticks = Math.floor((time + 1e-7) / 1000)
  return { ticks, remainder: Math.max(0, time - 1000 * ticks) }
}
