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
