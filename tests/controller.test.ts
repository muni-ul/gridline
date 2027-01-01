import { describe, expect, it } from 'vitest'
import { evaluateController, initialController, reference } from '../src/engine/controllers'
import type { Inputs } from '../src/engine/types'

const empty: Inputs = {
  ns: 0,
  ew: 0,
  nsSensor: false,
  ewSensor: false,
  clear: true,
  tick: 0,
  nsEmergency: false,
  ewEmergency: false,
}

describe('reference register', () => {
  it('T01 / T05 reproduces a complete fixed cycle from reset', () => {
    function replay() {
      let state = initialController(reference, 'fixed')
      return Array.from({ length: 27 }, (_, i) => {
        const snapshot = state
        state = evaluateController(reference, state, { ...empty, tick: i + 1 })
        expect(state.q).toBe(snapshot.d)
        return snapshot
      })
    }
    const cycle = replay()
    expect(cycle).toEqual(replay())
    expect(cycle.map((s) => s.phase).join('')).toBe(
      '5' + '0'.repeat(10) + '112' + '3'.repeat(10) + '445',
    )
    expect(cycle[0]).toMatchObject({ elapsed: 0, q: '101', d: '000', lamps: { ns: 'R', ew: 'R' } })
  })
})

const waiting: Inputs = { ...empty, nsSensor: true, ewSensor: true, ns: 10, ew: 1 }

describe('Moore controller and safety interlock', () => {
  it('does not let recovery bypass minimum green on a healthy controller', () => {
    const start = initialController(reference, 'adaptive')
    const green = evaluateController(reference, start, empty)
    const next = evaluateController(reference, green, { ...empty, injection: 'recover' })
    expect(next).toMatchObject({ phase: 0, elapsed: 1 })
  })
  it('T04 decodes every state across all sensor and priority combinations', () => {
    const lamps = ['GR', 'YR', 'RR', 'RG', 'RY', 'RR']
    for (let phase = 0; phase < 6; phase++) {
      for (let mask = 0; mask < 16; mask++) {
        const runtime = { ...initialController(reference, 'adaptive'), phase, elapsed: 0 }
        const input = {
          ...waiting,
          nsSensor: Boolean(mask & 1),
          ewSensor: Boolean(mask & 2),
          nsEmergency: Boolean(mask & 4),
          ewEmergency: Boolean(mask & 8),
          clear: false,
        }
        const result = evaluateController(reference, runtime, input)
        expect(result.phase).toBe(phase)
        expect(result.q).toBe(phase.toString(2).padStart(3, '0'))
        expect(result.lamps.ns + result.lamps.ew).toBe(lamps[phase])
        expect(result.raw).toEqual(result.lamps)
        expect(result.fault).toBeNull()
      }
    }
  })

  it('T05 retains minimum green, both yellow intervals and all-red until clear', () => {
    let state = initialController(reference, 'adaptive')
    const phases: number[] = []
    for (let tick = 1; tick <= 13; tick++) {
      state = evaluateController(reference, state, {
        ...waiting,
        tick,
        ewEmergency: true,
        clear: tick < 10 || tick === 13,
      })
      phases.push(state.phase)
    }
    expect(phases).toEqual([0, 0, 0, 0, 0, 0, 1, 1, 2, 2, 2, 2, 3])
  })

  it('T06 applies a maximum when demand competes, but can hold without demand', () => {
    let state = initialController(reference, 'adaptive')
    for (let tick = 1; tick <= 60; tick++) {
      state = evaluateController(reference, state, { ...empty, tick })
      expect(state.phase).toBe(0)
    }
    expect(evaluateController(reference, state, waiting).phase).toBe(1)
    state = initialController(reference, 'adaptive')
    const phases: number[] = []
    for (let tick = 1; tick <= 240; tick++) {
      state = evaluateController(reference, state, { ...waiting, tick })
      phases.push(state.phase)
    }
    for (let i = 0; i < 240; i += 24) {
      expect(phases.slice(i, i + 24).join('')).toBe('0'.repeat(12) + '112' + '3'.repeat(6) + '445')
    }
  })

  it('separates queue measurements, degraded detectors and ambulance requests', () => {
    const state = { ...initialController(reference, 'adaptive'), phase: 0, elapsed: 5 }
    expect(evaluateController(reference, state, { ...empty, ewSensor: true }).phase).toBe(1)
    expect(evaluateController(reference, state, { ...empty, ew: 7 }).phase).toBe(0)
    expect(evaluateController(reference, state, { ...empty, ewEmergency: true }).phase).toBe(1)
  })

  it.each(['fixed', 'adaptive'] as const)(
    'limits priority in %s mode under continuous requests',
    (mode) => {
      let state = initialController(reference, mode)
      let sequence = ''
      for (let tick = 1; tick <= 36; tick++) {
        state = evaluateController(reference, state, {
          ...waiting,
          tick,
          nsEmergency: true,
          ewEmergency: true,
        })
        sequence += state.phase
      }
      expect(sequence).toBe('000000112333333445'.repeat(2))
    },
  )

  it.each(['illegal', 'conflict', 'occupied'] as const)(
    'T08 latches %s until recovery and clearance',
    (injection) => {
      let state = initialController(reference, 'adaptive')
      state = evaluateController(reference, state, { ...empty, tick: 1 })
      state = evaluateController(reference, state, { ...empty, tick: 2, injection })
      const original = state.fault
      expect(original?.tick).toBe(2)
      if (injection === 'conflict') expect(state.raw).toEqual({ ns: 'G', ew: 'G' })
      if (injection === 'illegal') expect(state.q).toBe('110')
      for (let tick = 3; tick <= 6; tick++) {
        state = evaluateController(reference, state, { ...empty, tick })
        expect(state.lamps).toEqual({ ns: 'R', ew: 'R' })
        expect(state.fault).toEqual(original)
      }
      state = evaluateController(reference, state, { ...empty, tick: 7, injection: 'recover' })
      expect(state).toMatchObject({ phase: 5, elapsed: 0, fault: null })
      state = evaluateController(reference, state, { ...empty, tick: 8, clear: false })
      expect(state.phase).toBe(5)
      expect(evaluateController(reference, state, { ...empty, tick: 9 }).phase).toBe(0)
    },
  )

  it('trips on a stuck zone, unknown state or malformed definition', () => {
    let state = initialController(reference, 'adaptive')
    const invalid = structuredClone(reference)
    invalid.states[2].outputs = { ns: 'G', ew: 'G' }
    expect(evaluateController(invalid, state, empty).fault).toBeTruthy()
    expect(evaluateController(reference, { ...state, phase: 7 }, empty).q).toBe('111')
    for (let tick = 1; tick <= 8; tick++)
      state = evaluateController(reference, state, { ...empty, tick, clear: false })
    expect(state.fault).toMatchObject({ reason: 'Occupancy timeout', tick: 8 })
    expect(state.lamps).toEqual({ ns: 'R', ew: 'R' })
  })
})
