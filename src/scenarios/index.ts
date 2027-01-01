import type { Dir, Preset, ScenarioEvent } from '../engine/types'

export const scenarios = {
  mixed: { ns: 0.11, ew: 0.11 },
  rush: { ns: 0.11, ew: 0.22 },
  emergency: { ns: 0.11, ew: 0.11, ambulanceTick: 4 },
  fault: { ns: 0.11, ew: 0.11, conflictTick: 6 },
  burst: { ns: 0.1, ew: 0.1, firstTick: 12, interval: 45, count: 6 },
  empty: { ns: 0, ew: 0 },
}

// A separate random stream per tick keeps the same demand regardless of
// traffic conditions, controller decisions and manual injections.
export function stream(seed: number, tick: number) {
  let x = (seed ^ Math.imul(tick, 0x9e3779b1)) >>> 0
  return () => {
    x = (x + 0x6d2b79f5) | 0
    let z = Math.imul(x ^ (x >>> 15), x | 1)
    z ^= z + Math.imul(z ^ (z >>> 7), z | 61)
    return ((z ^ (z >>> 14)) >>> 0) / 4294967296
  }
}

export function arrivalsAt(
  preset: Preset,
  seed: number,
  tick: number,
  size: 1 | 2 = 2,
): ScenarioEvent[] {
  if (preset === 'empty') return []
  const next = stream(seed, tick)
  const events: ScenarioEvent[] = []
  const emit = (dir: Dir, junction: number, count = 1, ambulance = false) => {
    events.push({ kind: 'arrival', dir, junction, count, ambulance, tick, sequence: events.length })
  }
  const { ns, ew } = scenarios[preset]
  for (let i = 0; i < size; i++) {
    if (next() < ns) emit('N', i)
    if (next() < ns) emit('S', (size - 1) * size + i)
    if (next() < ew) emit('W', i * size)
    if (next() < ew) emit('E', i * size + size - 1)
  }
  if (preset === 'emergency' && tick === scenarios.emergency.ambulanceTick) emit('W', 0, 1, true)
  if (preset === 'fault' && tick === scenarios.fault.conflictTick) {
    events.push({
      kind: 'fault',
      junction: 0,
      injection: 'conflict',
      tick,
      sequence: events.length,
    })
  }
  const burst = scenarios.burst
  if (
    preset === 'burst' &&
    tick >= burst.firstTick &&
    (tick - burst.firstTick) % burst.interval === 0
  ) {
    for (let row = 0; row < size; row++) emit('W', row * size, burst.count)
  }
  return events
}

export function schedule(
  preset: Preset,
  seed: number,
  horizon: number,
  size: 1 | 2 = 2,
): ScenarioEvent[] {
  const events: ScenarioEvent[] = []
  for (let tick = 1; tick <= horizon; tick++) events.push(...arrivalsAt(preset, seed, tick, size))
  return events
}
