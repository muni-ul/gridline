export type Dir = 'N' | 'E' | 'S' | 'W'
export type Mode = 'fixed' | 'adaptive'
export type Lamp = 'R' | 'Y' | 'G'
export type Lights = { ns: Lamp; ew: Lamp }
export type Rule = { when: string; to: string }
export type Phase = { id: string; name: string; bits: string; outputs: Lights; rules: Rule[] }
export type Definition = {
  states: Phase[]
  reset: string
  min: number
  max: number
  fixed: number
  yellow: number
  red: number
}
export type Validation = { valid: boolean; errors: { index: number; message: string }[] }
export type Injection = 'illegal' | 'conflict' | 'occupied' | 'recover'
export type Detector = 'normal' | 'on' | 'off'
export type Inputs = {
  ns: number
  ew: number
  nsSensor: boolean
  ewSensor: boolean
  nsEmergency: boolean
  ewEmergency: boolean
  clear: boolean
  tick: number
  injection?: Injection
}
export type Fault = { reason: string; tick: number; bits: string; raw: Lights }
export type Runtime = {
  phase: number
  elapsed: number
  mode: Mode
  fault: Fault | null
  blocked: number
}
export type Decision = Runtime & {
  raw: Lights
  lamps: Lights
  q: string
  d: string
  reason: string
  moore: boolean
  mealy: boolean
}
export type Request = { id: number; dir: Dir }
export type Junction = {
  id: number
  x: number
  y: number
  control: Decision
  inputs: Inputs
  detector: Detector
  requests: Request[]
}
export type Vehicle = {
  id: number
  dir: Dir
  track: number
  pos: number
  speed: number
  path: number[]
  kind: 'car' | 'ambulance'
  spawnTick: number
  wait: number
}
export type Preset = 'mixed' | 'rush' | 'emergency' | 'fault' | 'burst' | 'empty'
export type Action =
  | { kind: 'arrival'; dir: Dir; junction: number; count: number; ambulance?: boolean }
  | { kind: 'fault'; junction: number; injection: Injection }
  | { kind: 'detector'; junction: number; detector: Detector }
  | { kind: 'cancel'; id: number }
  | { kind: 'mode'; mode: Mode }
export type ScenarioEvent = Action & { tick: number; sequence: number }
export type Metrics = {
  arrivals: number
  admitted: number
  completed: number
  queued: number
  peak: number
  queueSum: number
  completedWait: number
  totalWait: number
  attempts: number
  violations: number
  emergencies: { id: number; spawn: number; exit: number | null }[]
}
export type LogEntry = { tick: number; junction: number; text: string }
export type Config = { definition: Definition; automatic?: boolean }
export type World = {
  tick: number
  seed: number
  preset: Preset
  junctions: Junction[]
  vehicles: Vehicle[]
  exited?: Vehicle[]
  pending: Vehicle[]
  metrics: Metrics
  nextId: number
  mode: Mode
}
export type StepResult = { world: World; events: LogEntry[] }
