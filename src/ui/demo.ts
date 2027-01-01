import type { Session } from './session'
import { enqueue } from './session'

export const chapters = [
  [
    'Follow J-01',
    'The selected crossing shares its state with the controller and traces. Watch the green direction change.',
  ],
  [
    'Build a queue',
    'Ten cars have been added from east and west. A detector turns on when traffic stops.',
  ],
  [
    'Inspect clearance',
    'Yellow closes the stop line. Both directions must then wait for the crossing to empty.',
  ],
  [
    'Give priority',
    'An ambulance requests every crossing on its route. Even a priority request must wait for clearance.',
  ],
  ['Measure the result', 'Check completed trips, pending vehicles and waiting time together.'],
  [
    'Read the register',
    'Q stores the current phase. D predicts the next one if these inputs hold.',
  ],
] as const
export function chapter(tick: number) {
  return tick < 15 ? 0 : tick < 30 ? 1 : tick < 45 ? 2 : tick < 75 ? 3 : tick < 101 ? 4 : 5
}
export function demoEvents(s: Session) {
  const j = s.world.junctions[0]
  if (s.world.tick === 14) {
    return enqueue(enqueue(s, { kind: 'arrival', junction: 0, count: 5, dir: 'W' }), {
      kind: 'arrival',
      junction: 0,
      count: 5,
      dir: 'E',
    })
  }
  if (s.world.tick === 44) {
    const dir = [0, 4, 5].includes(j.control.phase) ? 'W' : 'N'
    return enqueue(s, { kind: 'arrival', junction: 0, count: 1, dir, ambulance: true })
  }
  return s
}
