import type { Decision, Definition, Inputs, Lights, Mode, Runtime } from '../types'

const signals: Lights[] = [
  { ns: 'G', ew: 'R' },
  { ns: 'Y', ew: 'R' },
  { ns: 'R', ew: 'R' },
  { ns: 'R', ew: 'G' },
  { ns: 'R', ew: 'Y' },
  { ns: 'R', ew: 'R' },
]

const names = ['NS green', 'NS yellow', 'All red', 'EW green', 'EW yellow', 'All red']

export const reference: Definition = {
  reset: 'S5',
  min: 6,
  max: 12,
  fixed: 10,
  yellow: 2,
  red: 1,
  states: names.map((name, i) => ({
    name,
    id: 'S' + i,
    bits: i.toString(2).padStart(3, '0'),
    outputs: { ...signals[i] },
    rules: (i % 3 === 0
      ? ['emergency', 'demand && opposing >= current']
      : [i % 3 === 1 ? 'elapsed >= yellow' : 'clear && elapsed >= red']
    ).map((when) => ({ when, to: 'S' + ((i + 1) % 6) })),
  })),
}

function advance(def: Definition, state: Runtime, input: Inputs) {
  const { elapsed, phase, mode } = state
  const time = elapsed + 1
  switch (phase % 3) {
    case 1:
      return time >= def.yellow
    case 2:
      return time >= def.red && input.clear
  }
  const [current, opposing, demand, emergency] =
    phase === 0
      ? [input.ns, input.ew, input.ewSensor, input.ewEmergency]
      : [input.ew, input.ns, input.nsSensor, input.nsEmergency]
  if (time < def.min) return false
  if (emergency) return true
  if (mode === 'fixed') return time >= def.fixed
  return demand && (opposing >= current || time >= def.max)
}

function decode(def: Definition, runtime: Runtime, input: Inputs, reason: string): Decision {
  const phase = runtime.phase
  const now = def.states[phase]
  const next = advance(def, runtime, input) ? (phase + 1) % 6 : phase
  return {
    ...runtime,
    raw: now.outputs,
    lamps: now.outputs,
    q: now.bits,
    d: def.states[next].bits,
    reason,
    moore: phase % 3 === 1,
    mealy:
      phase % 3 === 1 || (phase === 0 && input.ewEmergency) || (phase === 3 && input.nsEmergency),
  }
}

export function initialController(def: Definition, mode: Mode): Decision {
  return decode(
    def,
    {
      phase: def.states.findIndex((p) => p.id === def.reset),
      elapsed: 0,
      mode,
      fault: null,
      blocked: 0,
    },
    {
      ns: 0,
      ew: 0,
      nsSensor: false,
      ewSensor: false,
      clear: true,
      tick: 0,
      nsEmergency: false,
      ewEmergency: false,
    },
    'Reset clearance',
  )
}

export function evaluateController(def: Definition, runtime: Runtime, input: Inputs): Decision {
  const change = advance(def, runtime, input)
  const phase = change ? (runtime.phase + 1) % 6 : runtime.phase
  const elapsed = change ? 0 : runtime.elapsed + 1
  return decode(
    def,
    { ...runtime, phase, elapsed },
    input,
    change ? 'Timer complete' : 'Hold phase',
  )
}
