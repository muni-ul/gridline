import { ArrowRight, ChevronRight, Cpu, Timer, ShieldAlert, Radio } from 'lucide-react'
import type { Definition, Junction, Lamp, Mode } from '../engine/types'
import { Select } from '../ui/controls'
import { label } from '../ui/session'

const lamps = { G: 'Green', Y: 'Yellow', R: 'Red' }
export function Bits({ value }: { value: string }) {
  return (
    <span className="bits" aria-label={value}>
      {[...value].map((v, i) => (
        <b key={i} className={v === '1' ? 'high' : ''}>
          {v}
        </b>
      ))}
    </span>
  )
}

export function PhaseGraph({
  def,
  active,
  editing,
  choose,
}: {
  def: Definition
  active: number
  editing?: number
  choose?: (p: number) => void
}) {
  return (
    <div className="cycle" aria-label="Controller state cycle">
      {[0, 1, 2, 5, 4, 3].map((i) => {
        const n = def.states[i]
        const inner = (
          <>
            <b>{n.id}</b>
            <span>{n.name}</span>
          </>
        )
        const cls = 'node ' + (i === active ? 'active ' : '') + (editing === i ? 'editing ' : '')
        return (
          <div key={i} className={'cell p' + i}>
            {choose ? (
              <button className={cls} onClick={() => choose(i)} aria-pressed={editing === i}>
                {inner}
              </button>
            ) : (
              <div className={cls} aria-current={active === i ? 'step' : undefined}>
                {inner}
              </div>
            )}
            <span className="link">
              <ArrowRight size={18} />
            </span>
          </div>
        )
      })}
    </div>
  )
}

function Output({ axis, value }: { axis: string; value: Lamp }) {
  return (
    <div className="pair">
      <span>{axis}</span>
      <span className={'lamp ' + value}>
        {(['R', 'Y', 'G'] as const).map((c) => (
          <i key={c} className={c === value ? 'lit' : ''} />
        ))}
        <b>{lamps[value]}</b>
      </span>
    </div>
  )
}

export function Inspector({
  j,
  def,
  mode,
  onMode,
  recover,
}: {
  j: Junction
  def: Definition
  mode: Mode
  onMode: (mode: Mode) => void
  recover: () => void
}) {
  const c = j.control,
    s = def.states[c.phase],
    i = j.inputs
  const color = c.lamps.ns === 'R' ? c.lamps.ew : c.lamps.ns
  return (
    <section className="panel inspector" aria-label={'Controller ' + label(j.id)}>
      <header>
        <h2>
          <Cpu />
          Controller <span className="tag">{label(j.id)}</span>
        </h2>
        <Select
          name="Controller mode"
          value={mode}
          options={{ adaptive: 'Adaptive', fixed: 'Fixed timer' }}
          onChange={onMode}
        />
      </header>
      {c.fault ? (
        <div className="fault-strip">
          <ShieldAlert />
          <div>
            <strong>All red · {c.fault.reason}</strong>
            <br />
            Tick {c.fault.tick} · Q {c.fault.bits} · raw NS/EW {c.fault.raw.ns}/{c.fault.raw.ew}
          </div>
          <button onClick={recover}>Recover</button>
        </div>
      ) : (
        <div className="phase-summary">
          <div className="row">
            <span className={'phase ' + color}>
              <i /> {s.id} <span>·</span> {s.name}
            </span>
            <span className="elapsed">
              <Timer />
              {c.elapsed} s
            </span>
          </div>
          <div className="row registers">
            Current Q <Bits value={c.q} />
            <ArrowRight />
            Next D <Bits value={c.d} />
          </div>
        </div>
      )}
      <div className="graph">
        <div className="eyebrow">State machine</div>
        <PhaseGraph def={def} active={c.fault ? -1 : c.phase} />
      </div>
      <div className="io">
        <div>
          <div className="eyebrow">Inputs</div>
          {(['ns', 'ew'] as const).map((a) => (
            <div className="pair" key={a}>
              <span>{a.toUpperCase()} sensor</span>
              <small>{i[a]} queued</small>
              <b className={i[(a + 'Sensor') as 'nsSensor' | 'ewSensor'] ? 'bit on' : 'bit'}>
                {Number(a === 'ns' ? i.nsSensor : i.ewSensor)}
              </b>
            </div>
          ))}
          <div className="pair">
            <span>Emergency</span>
            <b className={'bit ' + (i.nsEmergency || i.ewEmergency ? 'hot' : '')}>
              {Number(i.nsEmergency || i.ewEmergency)}
            </b>
          </div>
        </div>
        <div>
          <div className="eyebrow">Outputs</div>
          <Output axis="NS" value={c.lamps.ns} />
          <Output axis="EW" value={c.lamps.ew} />
          <div className="pair">
            <span>All red</span>
            <b className={'bit ' + (color === 'R' ? 'hot' : '')}>{Number(color === 'R')}</b>
          </div>
        </div>
      </div>
      <div className="reason">
        <Radio size={16} />
        <span>
          {j.detector !== 'normal'
            ? 'Degraded · NS stuck ' + j.detector
            : c.reason === 'Zone clear'
              ? 'Clearance complete'
              : c.reason}
        </span>
        <ChevronRight />
        <span>Zone {i.clear ? 'clear' : 'busy'}</span>
      </div>
    </section>
  )
}
