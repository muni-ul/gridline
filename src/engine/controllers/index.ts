import type { Decision, Definition, Inputs, Lights, Mode, Runtime, Validation } from '../types'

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

// Allow only the six-state ring. Every non-hold edge leads to its physical successor.
export function validateController(value: unknown): Validation {
  const def = value as Definition
  const errors: Validation['errors'] = []
  const fail = (index: number, message: string) => {
    errors.push({ index, message })
  }
  if (!Array.isArray(def?.states) || def.states.length !== 6) {
    fail(-1, 'Expected six states')
    return { valid: false, errors }
  }
  if (
    ![def.min, def.max, def.fixed, def.yellow, def.red].every(Number.isInteger) ||
    def.min < 6 ||
    def.max < def.min ||
    def.max > 60 ||
    def.fixed < def.min ||
    def.fixed > 60 ||
    def.yellow < 2 ||
    def.yellow > 10 ||
    def.red < 1 ||
    def.red > 10
  )
    fail(-1, 'Invalid phase timers')
  const ids = new Set<string>()
  const bits = new Set<string>()
  for (let i = 0; i < 6; i++) {
    const state = def.states[i]
    if (!state) {
      fail(i, 'Missing state')
      continue
    }
    if (
      typeof state.id !== 'string' ||
      !/^[A-Za-z][A-Za-z0-9_]{0,11}$/.test(state.id) ||
      ids.has(state.id)
    )
      fail(i, 'Invalid or duplicate state ID')
    if (typeof state.name !== 'string' || !state.name.trim() || state.name.length > 40)
      fail(i, 'Invalid state name')
    if (
      typeof state.bits !== 'string' ||
      !/^(0[01]{2}|10[01])$/.test(state.bits) ||
      bits.has(state.bits)
    )
      fail(i, 'Illegal or duplicate state code')
    ids.add(state.id)
    bits.add(state.bits)
    const { ns, ew } = signals[i]
    if (state.outputs?.ns !== ns || state.outputs.ew !== ew)
      fail(i, 'Expected NS ' + ns + ' and EW ' + ew)
    const required = reference.states[i].rules
    if (
      !Array.isArray(state.rules) ||
      state.rules.length !== required.length ||
      required.some(
        (rule, j) =>
          state.rules[j]?.when !== rule.when || state.rules[j]?.to !== def.states[(i + 1) % 6]?.id,
      )
    )
      fail(i, 'Expected reference rules and safe successor')
  }
  if (typeof def.reset !== 'string' || ![def.states[2]?.id, def.states[5]?.id].includes(def.reset))
    fail(-1, 'Reset must select an all-red state')
  return { valid: !errors.length, errors }
}

const red: Lights = { ns: 'R', ew: 'R' }
const bothGreen: Lights = { ns: 'G', ew: 'G' }
const blockedLimit = 8

function advance(def: Definition, state: Runtime, input: Inputs) {
  const { elapsed, phase, mode } = state
  const time = elapsed + 1
  const hold = (reason: string) => ({ phase, reason })
  const change = (reason: string) => ({ phase: (phase + 1) % 6, reason })

  if (phase % 3 === 1)
    return time >= def.yellow ? change('Yellow complete') : hold('Yellow clearance')
  if (phase % 3 === 2) {
    if (!input.clear) return hold('Zone occupied')
    return time >= def.red ? change('Zone clear') : hold('All-red clearance')
  }
  if (time < def.min) return hold('Minimum green')
  if (phase === 0 ? input.ewEmergency : input.nsEmergency) return change('Ambulance priority')
  if (mode === 'fixed')
    return time >= def.fixed ? change('Fixed timer expired') : hold('Fixed green')

  const ns = input.nsSensor ? Math.max(1, input.ns) : 0
  const ew = input.ewSensor ? Math.max(1, input.ew) : 0
  const [current, opposing] = phase === 0 ? [ns, ew] : [ew, ns]
  if (opposing === 0) return hold('No opposing demand')
  if (time >= def.max) return change('Maximum green')
  if (opposing >= current) return change('Opposing demand')
  return hold('Serving larger queue')
}

function decode(def: Definition, runtime: Runtime, input: Inputs, reason: string): Decision {
  const phase = runtime.phase
  const now = def.states[phase]
  const next = advance(def, runtime, input).phase
  // A handoff indicator in the teaching circuit never actuates a lamp.
  const yellow = phase % 3 === 1
  const priority = (phase === 0 && input.ewEmergency) || (phase === 3 && input.nsEmergency)
  return {
    ...runtime,
    raw: { ...now.outputs },
    lamps: { ...now.outputs },
    q: now.bits,
    d: def.states[next].bits,
    reason,
    moore: yellow,
    mealy: yellow || priority,
  }
}

function trip(
  runtime: Runtime,
  tick: number,
  reason: string,
  bits = '110',
  raw: Lights = red,
): Decision {
  // Retain the first diagnostic until an explicit recovery edge.
  const fault = runtime.fault ?? { reason, tick, bits, raw: { ...raw } }
  const phase =
    Number.isInteger(runtime.phase) && runtime.phase >= 0 && runtime.phase < 6 ? runtime.phase : 5
  return {
    ...runtime,
    phase,
    fault,
    raw: { ...fault.raw },
    lamps: { ...red },
    q: fault.bits,
    d: fault.bits,
    reason: fault.reason,
    moore: false,
    mealy: false,
  }
}

const idle: Inputs = {
  ns: 0,
  ew: 0,
  nsSensor: false,
  ewSensor: false,
  clear: true,
  tick: 0,
  nsEmergency: false,
  ewEmergency: false,
}

function reset(def: Definition, mode: Mode, input: Inputs, reason: string): Decision {
  const phase = def.states.findIndex((s) => s.id === def.reset)
  return decode(def, { phase, elapsed: 0, mode, fault: null, blocked: 0 }, input, reason)
}

export function initialController(def: Definition, mode: Mode): Decision {
  const result = validateController(def)
  if (!result.valid)
    return trip(
      { phase: 5, elapsed: 0, mode, fault: null, blocked: 0 },
      0,
      result.errors[0].message,
    )
  return reset(def, mode, idle, 'Reset clearance')
}

export function evaluateController(def: Definition, runtime: Runtime, input: Inputs): Decision {
  const { mode, phase } = runtime
  const { injection, tick } = input
  if (runtime.fault && injection !== 'recover') return trip(runtime, tick, runtime.fault.reason)
  const result = validateController(def)
  if (!result.valid) {
    const state = def?.states?.[phase]
    const raw = state?.outputs
    if (raw?.ew === 'G' && raw.ns === 'G')
      return trip(runtime, tick, 'Conflicting greens', state.bits, bothGreen)
    return trip(runtime, tick, result.errors[0].message)
  }
  if (runtime.fault && injection === 'recover') return reset(def, mode, input, 'Recovery clearance')
  if (injection === 'illegal' || !Number.isInteger(phase) || phase < 0 || phase > 5)
    return trip(runtime, tick, 'Illegal register', phase === 7 ? '111' : '110')
  const bits = def.states[phase].bits
  if (injection === 'conflict') return trip(runtime, tick, 'Conflicting greens', bits, bothGreen)
  if (injection === 'occupied')
    return trip(runtime, tick, 'Occupancy timeout', bits, def.states[phase].outputs)

  const decision = advance(def, runtime, input)
  const change = decision.phase !== phase
  const blocked = phase % 3 === 2 && !input.clear ? runtime.blocked + 1 : 0
  if (blocked >= blockedLimit) return trip({ ...runtime, blocked }, tick, 'Occupancy timeout', bits)
  return decode(
    def,
    {
      phase: decision.phase,
      elapsed: change ? 0 : runtime.elapsed + 1,
      mode,
      fault: null,
      blocked,
    },
    input,
    decision.reason,
  )
}
