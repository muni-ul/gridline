import { ArrowRight, CircuitBoard } from 'lucide-react'
import type { Junction } from '../engine/types'
import { label } from '../ui/session'
import { Bits } from './Inspector'

export function Circuit({ j }: { j: Junction }) {
  const { control: c, inputs: i } = j
  return (
    <section className="panel circuit">
      <header>
        <h2>
          <CircuitBoard />
          Live circuit <span className="tag">{label(j.id)}</span>
        </h2>
        <small>Rising edge · {i.tick} s</small>
      </header>
      <div className="wire">
        <div>
          <small>Next-state logic</small>
          <b>
            D <Bits value={c.d} />
          </b>
        </div>
        <ArrowRight />
        <div>
          <small>3 D flip-flops</small>
          <b>
            Q <Bits value={c.q} />
          </b>
        </div>
        <ArrowRight />
        <div>
          <small>Decode → guard</small>
          <b>
            {c.raw.ns}/{c.raw.ew} → {c.lamps.ns}/{c.lamps.ew}
          </b>
        </div>
      </div>
      <div className="feedback">
        Q feedback · elapsed {c.elapsed} s · NS {i.ns} / EW {i.ew} queued
      </div>
      <h3>Handoff indicator</h3>
      <div className="comparison">
        <span>
          Moore · Q only <b className={c.moore ? 'G' : ''}>{Number(c.moore)}</b>
        </span>
        <span>
          Mealy · Q + inputs <b className={c.mealy ? 'G' : ''}>{Number(c.mealy)}</b>
        </span>
      </div>
      <p>
        Moore signals a handoff during yellow. Mealy also reacts to an opposing ambulance sampled on
        green. Neither drives the lamps. D assumes unchanged inputs at the next edge.
      </p>
    </section>
  )
}
