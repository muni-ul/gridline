import { ArrowUpRight, ChartNoAxesCombined, ListTree } from 'lucide-react'
import type { Junction, LogEntry } from '../engine/types'
import { clock, label, type Sample } from '../ui/session'
export type Signal = { name: string; color: string; read: (j: Junction) => boolean }
const blue = '#69a9ff',
  green = '#45deae',
  amber = '#ffbe61',
  red = '#ff7b87'
export const channels: Signal[] = [
  { name: 'CLK', color: blue, read: () => true },
  { name: 'NS_G', color: green, read: (j) => j.control.lamps.ns === 'G' },
  { name: 'EW_G', color: green, read: (j) => j.control.lamps.ew === 'G' },
  {
    name: 'ALL_RED',
    color: red,
    read: (j) => j.control.lamps.ns === 'R' && j.control.lamps.ew === 'R',
  },
  { name: 'NS_Y', color: amber, read: (j) => j.control.lamps.ns === 'Y' },
  { name: 'EW_Y', color: amber, read: (j) => j.control.lamps.ew === 'Y' },
  ...(['q', 'd'] as const).flatMap((key) =>
    [2, 1, 0].map((bit) => ({
      name: key.toUpperCase() + bit,
      color: key === 'q' ? blue : '#b89bff',
      read: (j: Junction) => j.control[key][2 - bit] === '1',
    })),
  ),
  { name: 'NS_SENSOR', color: blue, read: (j) => j.inputs.nsSensor },
  { name: 'EW_SENSOR', color: blue, read: (j) => j.inputs.ewSensor },
  { name: 'EMERGENCY', color: amber, read: (j) => j.inputs.nsEmergency || j.inputs.ewEmergency },
  { name: 'FAULT', color: red, read: (j) => !!j.control.fault },
  { name: 'ZONE_CLEAR', color: green, read: (j) => j.inputs.clear },
]

export function Wave({
  values,
  color,
  offset,
  count,
  clk,
}: {
  values: boolean[]
  color: string
  offset: number
  count: number
  clk: boolean
}) {
  const points = clk ? values.flatMap(() => [true, false]) : values
  const stride = clk ? 5 : 10
  const d = points
    .map((v, i) => (i === 0 ? 'M' + offset * 10 + ' ' : 'V') + (v ? 3 : 16) + 'h' + stride)
    .join('')
  return (
    <svg viewBox={'0 0 ' + count * 10 + ' 20'} preserveAspectRatio="none" aria-hidden>
      <path d={d + 'V19H' + offset * 10 + 'Z'} fill={color} fillOpacity=".045" />
      <path d={d} stroke={color} strokeWidth="1.6" fill="none" vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

export function Trace({
  trace,
  selected,
  open,
}: {
  trace: Sample[]
  selected: number
  open?: () => void
}) {
  const count = 24,
    data = trace.slice(-count),
    end = data.at(-1)!.tick
  return (
    <section className="panel trace" aria-label={'Live trace ' + label(selected)}>
      <header>
        <h2>
          <ChartNoAxesCombined />
          Logic analyzer <span className="tag">{label(selected)}</span>
        </h2>
        {open && (
          <button className="text-btn" onClick={open}>
            Expand <ArrowUpRight />
          </button>
        )}
      </header>
      <div className="trace-plot">
        <div className="tracks">
          {channels.slice(0, 4).map((s, index) => {
            const values = data.map((sample) => s.read(sample.junctions[selected]))
            return (
              <div key={s.name} className="track">
                <span style={{ color: s.color }}>{s.name}</span>
                <Wave
                  values={values}
                  color={s.color}
                  offset={count - data.length}
                  count={count}
                  clk={!index}
                />
              </div>
            )
          })}
        </div>
        <div className="axis">
          {Array.from({ length: 7 }, (_, i) => end - 24 + 4 * i).map((tick, i) => (
            <span key={i}>{tick >= 0 ? tick + 's' : ''}</span>
          ))}
        </div>
      </div>
    </section>
  )
}

export function Events({ log, showAll }: { log: LogEntry[]; showAll: () => void }) {
  return (
    <section className="panel events">
      <header>
        <h2>
          <ListTree />
          Event log
        </h2>
        <button className="text-btn" onClick={showAll}>
          View all <ArrowUpRight />
        </button>
      </header>
      <div className="entries">
        {log.slice(0, 5).map((e, i) => (
          <Entry e={e} key={i} />
        ))}
      </div>
    </section>
  )
}
export function Entry({ e }: { e: LogEntry }) {
  return (
    <div className="entry">
      <time>{clock(e.tick)}</time>
      <b>{e.junction >= 0 ? label(e.junction) : 'City'}</b>
      <span title={e.text}>{e.text}</span>
    </div>
  )
}
