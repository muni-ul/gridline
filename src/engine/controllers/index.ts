import { parseRule, type Predicate } from './grammar'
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
    bits: i.toString(2).padStart(Math.max(1, Math.ceil(Math.log2(names.length))), '0'),
    outputs: { ...signals[i] },
    rules: (i % 3 === 0
      ? ['emergency', 'demand && opposing >= current']
      : [i % 3 === 1 ? 'elapsed >= yellow' : 'clear && elapsed >= red']
    ).map((when) => ({ when, to: 'S' + ((i + 1) % 6) })),
  })),
}

// A compiled record is internal. The save format always consists of plain data.
type Branch = { test: Predicate; phase: number }
type Program = Branch[][]

function compile(value: unknown) {
  const def = value as Definition
  const errors: Validation['errors'] = []
  const program: Program = Array.from({ length: 6 }, () => [])
  const fail = (index: number, message: string) => {
    errors.push({ index, message })
  }
  if (!Array.isArray(def?.states) || def.states.length !== 6) {
    fail(-1, 'Use exactly six states.')
    return { valid: false, errors, program }
  }
  if (![def.min, def.max, def.fixed, def.yellow, def.red].every(Number.isInteger)) {
    fail(-1, 'Timers must be whole seconds.')
    return { valid: false, errors, program }
  }
  if (
    def.min < 6 ||
    def.min > 60 ||
    def.max < def.min ||
    def.max > 60 ||
    def.fixed < def.min ||
    def.fixed > 60
  )
    fail(-1, 'Green timers range from 6 to 60 s. Fixed and maximum cannot be below minimum.')
  if (def.yellow < 2 || def.yellow > 10 || def.red < 1 || def.red > 10)
    fail(-1, 'Use 2–10 s of yellow and 1–10 s of all-red.')

  for (let i = 0; i < 6; i++) {
    const state = def.states[i]
    if (!state) {
      fail(i, 'Missing state.')
      continue
    }
    if (
      typeof state.id !== 'string' ||
      !/^[A-Za-z][A-Za-z0-9_]{0,11}$/.test(state.id) ||
      def.states.some((other, j) => j !== i && other?.id === state.id)
    )
      fail(
        i,
        'Use a unique ID of up to 12 letters, digits and underscores, starting with a letter.',
      )
    if (typeof state.name !== 'string' || !state.name.trim() || state.name.length > 40)
      fail(i, 'Use a name of 1 to 40 characters.')
    if (
      typeof state.bits !== 'string' ||
      !/^(0[01]{2}|10[01])$/.test(state.bits) ||
      def.states.some((other, j) => j !== i && other?.bits === state.bits)
    )
      fail(i, 'Choose a unique 3-bit code in 000–101.')
    const { ns, ew } = signals[i]
    if (state.outputs?.ns !== ns || state.outputs.ew !== ew)
      fail(
        i,
        state.outputs?.ns === 'G' && state.outputs.ew === 'G'
          ? 'Conflicting greens. Both approaches cannot go at once.'
          : 'This phase requires NS ' + ns + ' and EW ' + ew + '.',
      )
    const successor = (i + 1) % 6
    const id = def.states[successor]?.id
    const target = typeof id === 'string' ? id : '(missing state)'
    if (!Array.isArray(state.rules) || !state.rules.length || state.rules.length > 8) {
      fail(i, 'Specify 1–8 rules in first-match order.')
      continue
    }
    // The two interstitial transitions are fixed, with editable dwell times.
    if (i % 3 !== 0) {
      const required = reference.states[i].rules[0].when
      if (
        state.rules.length !== 1 ||
        state.rules[0]?.when !== required ||
        state.rules[0].to !== target
      )
        fail(i, 'Clearance must advance to ' + target + ' on ' + required + '.')
      continue
    }
    const seen = new Set<string>()
    let reachable = false
    for (let j = 0; j < state.rules.length; j++) {
      const rule = state.rules[j]
      const prefix = 'Rule ' + (j + 1) + ' · '
      if (typeof rule?.when !== 'string' || typeof rule.to !== 'string') {
        fail(i, prefix + 'Specify a Boolean condition and target.')
        continue
      }
      if (rule.to !== target && rule.to !== state.id) {
        fail(i, prefix + 'Hold here or advance to ' + target + ' for yellow.')
        continue
      }
      if (rule.when.length > 160) {
        fail(i, prefix + 'Use at most 160 characters.')
        continue
      }
      const key = rule.when.replace(/\s/g, '')
      if (seen.has(key) || seen.has('true')) {
        fail(i, prefix + 'An earlier rule already covers this condition.')
        continue
      }
      seen.add(key)
      try {
        const test = parseRule(rule.when)
        const phase = rule.to === target ? successor : i
        if (phase === successor && key !== 'false') reachable = true
        program[i].push({ test, phase })
      } catch (error) {
        fail(i, prefix + (error instanceof Error ? error.message : 'Invalid condition.'))
      }
    }
    // With one required successor per state, this proves structural reachability
    // around the entire ring, regardless of which clearance state is reset.
    if (!reachable) fail(i, 'Add a transition to ' + target + ' to keep the cycle reachable.')
  }
  if (typeof def.reset !== 'string' || ![def.states[2]?.id, def.states[5]?.id].includes(def.reset))
    fail(-1, 'Reset must select an all-red state.')
  return { valid: !errors.length, errors, program }
}

export function validateController(value: unknown): Validation {
  const { valid, errors } = compile(value)
  return { valid, errors }
}

// Keep the shared reference immutable so compiled predicates cannot become stale.
// Edited definitions are independently validated before every clock edge.
for (const state of reference.states) {
  for (const rule of state.rules) Object.freeze(rule)
  Object.freeze(state.rules)
  Object.freeze(state.outputs)
  Object.freeze(state)
}
Object.freeze(reference.states)
Object.freeze(reference)

const defaultPlan = compile(reference)
function inspect(def: Definition) {
  return def === reference ? defaultPlan : compile(def)
}

const red: Lights = { ns: 'R', ew: 'R' }
const bothGreen: Lights = { ns: 'G', ew: 'G' }
const blockedLimit = 8

function advance(def: Definition, state: Runtime, input: Inputs, program: Program) {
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
  const emergency = phase === 0 ? input.ewEmergency : input.nsEmergency
  if (mode === 'fixed') {
    if (emergency) return change('Ambulance priority')
    return time >= def.fixed ? change('Fixed timer expired') : hold('Fixed green')
  }

  const ns = input.nsSensor ? Math.max(1, input.ns) : 0
  const ew = input.ewSensor ? Math.max(1, input.ew) : 0
  const [current, opposing] = phase === 0 ? [ns, ew] : [ew, ns]
  const sample = {
    current,
    opposing,
    demand: opposing > 0,
    emergency,
    clear: input.clear,
    elapsed: time,
    min: def.min,
    max: def.max,
  }
  // First-match priority resolves overlapping conditions deterministically.
  const match = program[phase].findIndex((rule) => rule.test(sample))
  // Priority, idle hold and a bounded demand cap are independent of edited rules.
  if (emergency) return change('Ambulance priority')
  if (opposing === 0) return hold('No opposing demand')
  if (time >= def.max) return change('Maximum green')
  if (match === -1) return hold(current > opposing ? 'Serving larger queue' : 'Default hold')
  const branch = program[phase][match]
  const condition = def.states[phase].rules[match].when
  if (branch.phase === phase) return hold('Rule ' + (match + 1) + ' holds green')
  return change(
    condition === 'demand && opposing >= current'
      ? 'Opposing demand'
      : 'Rule ' + (match + 1) + ' matched',
  )
}

function decode(
  def: Definition,
  runtime: Runtime,
  input: Inputs,
  reason: string,
  program: Program,
): Decision {
  const phase = runtime.phase
  const now = def.states[phase]
  const next = advance(def, runtime, input, program).phase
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

function reset(
  def: Definition,
  mode: Mode,
  input: Inputs,
  reason: string,
  program: Program,
): Decision {
  const phase = def.states.findIndex((s) => s.id === def.reset)
  return decode(def, { phase, elapsed: 0, mode, fault: null, blocked: 0 }, input, reason, program)
}

export function initialController(def: Definition, mode: Mode): Decision {
  const result = inspect(def)
  if (!result.valid)
    return trip(
      { phase: 5, elapsed: 0, mode, fault: null, blocked: 0 },
      0,
      result.errors[0].message,
    )
  return reset(def, mode, idle, 'Reset clearance', result.program)
}

export function evaluateController(def: Definition, runtime: Runtime, input: Inputs): Decision {
  const { mode, phase } = runtime
  const { injection, tick } = input
  if (runtime.fault && injection !== 'recover') return trip(runtime, tick, runtime.fault.reason)
  const result = inspect(def)
  if (!result.valid) {
    const state = def?.states?.[phase]
    const raw = state?.outputs
    if (raw?.ew === 'G' && raw.ns === 'G')
      return trip(runtime, tick, 'Conflicting greens', state.bits, bothGreen)
    return trip(runtime, tick, result.errors[0].message)
  }
  if (runtime.fault && injection === 'recover')
    return reset(def, mode, input, 'Recovery clearance', result.program)
  if (injection === 'illegal' || !Number.isInteger(phase) || phase < 0 || phase > 5)
    return trip(runtime, tick, 'Illegal register', phase === 7 ? '111' : '110')
  const bits = def.states[phase].bits
  if (injection === 'conflict') return trip(runtime, tick, 'Conflicting greens', bits, bothGreen)
  if (injection === 'occupied')
    return trip(runtime, tick, 'Occupancy timeout', bits, def.states[phase].outputs)

  const decision = advance(def, runtime, input, result.program)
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
    result.program,
  )
}
