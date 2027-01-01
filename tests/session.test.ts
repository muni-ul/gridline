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

import { demoEvents } from '../src/ui/demo'
it('runs the tour against real demand and clears the full priority corridor', () => {
  let s = restart()
  let clearance = false
  for (let t = 0; t < 125; t++) {
    s = advance(demoEvents(s))
    if (t >= 29 && t < 44 && s.world.junctions[0].control.phase % 3 === 1) clearance = true
    if (t === 44) expect(s.world.junctions.filter((j) => j.requests.length)).toHaveLength(2)
  }
  expect(clearance).toBe(true)
  expect(s.world.metrics.emergencies[0].exit).not.toBeNull()
  expect(s.world.metrics.violations).toBe(0)
  expect(s.world.junctions.every((j) => !j.requests.length)).toBe(true)
})
