import { expect, it } from 'vitest'
import { accumulate, advance, restart } from '../src/ui/session'

it('T02 retains fractional time independent of render cadence and speed', () => {
  const play = (fps: number, speed: number) => {
    let s = restart(),
      remainder = 0
    for (let f = 0; f < (48 * fps) / speed; f++) {
      const dt = accumulate(remainder, 1000 / fps, speed)
      remainder = dt.remainder
      for (let i = 0; i < dt.ticks; i++) s = advance(s)
    }
    expect(s.world.tick).toBe(48)
    return s
  }
  expect(play(24, 0.5)).toEqual(play(60, 4))
})
