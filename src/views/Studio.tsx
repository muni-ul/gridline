import { useRef, useState } from 'react'
import {
  ArrowUp,
  ArrowDown,
  Check,
  Download,
  FolderOpen,
  GitFork,
  Plus,
  Save,
  Trash2,
  Upload,
} from 'lucide-react'
import { reference, validateController } from '../engine/controllers'
import type { Definition, Lamp, World } from '../engine/types'
import { download, JunctionSelect, Select } from '../ui/controls'
import { PhaseGraph } from './Inspector'
import { Circuit } from './Circuit'
import './studio.css'

const key = 'gridline.controller.v1'
const lights: Record<Lamp, string> = { R: 'Red', Y: 'Yellow', G: 'Green' }
const timers = {
  min: 'Min green',
  max: 'Max green',
  fixed: 'Fixed green',
  yellow: 'Yellow',
  red: 'All red',
}
type Props = {
  world: World
  active: Definition
  selected: number
  onSelect: (n: number) => void
  apply: (d: Definition) => void
}

export function Studio({ world, active, selected, onSelect, apply }: Props) {
  const [draft, setDraft] = useState(active)
  const [index, choose] = useState(0)
  const [notice, setNotice] = useState('')
  const file = useRef<HTMLInputElement>(null)
  const validation = validateController(draft)
  const { valid, errors } = validation
  const state = draft.states[index]
  const j = world.junctions[selected],
    c = j.control
  const changed = JSON.stringify(draft) !== JSON.stringify(active)
  const edit = (fn: (d: Definition) => void) => {
    const d = structuredClone(draft)
    fn(d)
    setDraft(d)
    setNotice('')
  }
  function rename(id: string) {
    edit((d) => {
      if (d.reset === state.id) d.reset = id
      for (const n of d.states) for (const r of n.rules) if (r.to === state.id) r.to = id
      d.states[index].id = id
    })
  }
  function move(i: number, delta: number) {
    edit((d) => {
      const a = d.states[index].rules
      a.splice(i + delta, 0, ...a.splice(i, 1))
    })
  }
  function save() {
    try {
      localStorage.setItem(key, JSON.stringify(draft))
      setNotice('Saved to this browser.')
    } catch {
      setNotice('Storage unavailable. Export the definition as JSON.')
    }
  }
  async function load(source?: File) {
    try {
      if (source && source.size > 64000) throw Error('Controller files must be under 64 KB.')
      const text = source ? await source.text() : localStorage.getItem(key)
      if (!text) throw Error('No saved controller in this browser.')
      const data: unknown = JSON.parse(text)
      const check = validateController(data)
      if (!check.valid) throw Error(check.errors[0].message)
      setDraft(data as Definition)
      choose(0)
      setNotice('Loaded into the editor. Apply to run it.')
    } catch (e) {
      setNotice('Load failed. ' + (e instanceof Error ? e.message : 'Check the file.'))
    }
  }
  return (
    <main className="studio">
      <div className="view-heading">
        <h1>FSM Studio</h1>
        <JunctionSelect world={world} selected={selected} onSelect={onSelect} />
        <div className="actions">
          <button
            onClick={() => {
              setDraft(reference)
              setNotice('Reference restored in editor. Apply to run it.')
            }}
          >
            Reference
          </button>
          <button disabled={!valid} onClick={save}>
            <Save />
            Save
          </button>
          <button onClick={() => load()}>
            <FolderOpen />
            Load
          </button>
          <button onClick={() => file.current?.click()}>
            <Upload />
            Import
          </button>
          <input
            hidden
            type="file"
            ref={file}
            accept=".json"
            onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) load(f)
              e.target.value = ''
            }}
          />
          <button
            disabled={!valid}
            onClick={() =>
              download('controller.json', JSON.stringify(draft, null, 2), 'application/json')
            }
          >
            <Download />
            JSON
          </button>
          <button
            className="primary"
            disabled={!valid}
            onClick={() => {
              apply(draft)
              setNotice('Applied to all intersections. Reset to clearance.')
            }}
          >
            <Check />
            Apply controller
          </button>
        </div>
      </div>
      <div className="studio-info" role="status">
        {notice ||
          (changed
            ? 'Unapplied edits. Apply resets the network, clock and measurements.'
            : 'Editing the active controller. Apply resets the simulation.')}
      </div>
      <div className="studio-layout">
        <section className="panel diagram">
          <header>
            <h2>
              <GitFork />
              State cycle
            </h2>
            <small>Blue live · mint editing</small>
          </header>
          <div className="diagram-body">
            <div className="state-list">
              {draft.states.map((n, i) => (
                <button
                  key={i}
                  onClick={() => choose(i)}
                  aria-pressed={index === i}
                  className={c.phase === i ? 'current' : ''}
                >
                  <b>{n.id}</b>
                  <span>{n.bits}</span>
                </button>
              ))}
            </div>
            <PhaseGraph
              def={draft}
              active={c.fault ? -1 : c.phase}
              editing={index}
              choose={choose}
            />
          </div>
        </section>
        <section className="panel property">
          <header>
            <h2>State properties</h2>
            <span className={valid ? 'G' : 'R'}>
              {valid ? 'Valid definition' : errors.length + ' validation errors'}
            </span>
          </header>
          <div className="fields">
            <label>
              ID
              <input value={state.id} onChange={(e) => rename(e.target.value)} />
            </label>
            <label>
              Phase name
              <input
                value={state.name}
                onChange={(e) => edit((d) => (d.states[index].name = e.target.value))}
              />
            </label>
            <label>
              Bits
              <input
                value={state.bits}
                onChange={(e) => edit((d) => (d.states[index].bits = e.target.value))}
              />
            </label>
            {(['ns', 'ew'] as const).map((a) => (
              <div key={a}>
                {a.toUpperCase()} lamp
                <Select
                  name={a.toUpperCase() + ' lamp'}
                  options={lights}
                  value={state.outputs[a]}
                  onChange={(v) => edit((d) => (d.states[index].outputs[a] = v))}
                />
              </div>
            ))}
          </div>
          {errors
            .filter((e) => e.index === index)
            .map((e, i) => (
              <p key={i} className="R" role="alert">
                {e.message}
              </p>
            ))}
          <div className="rule-heading">
            <h3>Transition priority</h3>
            <small>First match wins · otherwise hold</small>
          </div>
          {state.rules.map((r, i) => (
            <div className="rule" key={i}>
              <b>{i + 1}</b>
              <input
                aria-label={'Condition ' + (i + 1)}
                readOnly={index % 3 !== 0}
                value={r.when}
                onChange={(e) => edit((d) => (d.states[index].rules[i].when = e.target.value))}
              />
              <Select
                name={'Destination ' + (i + 1)}
                options={Object.fromEntries(
                  draft.states
                    .filter(
                      (_, idx) => idx === (index + 1) % 6 || (idx === index && index % 3 === 0),
                    )
                    .map((n) => [n.id, n.id]),
                )}
                value={r.to}
                onChange={(v) => edit((d) => (d.states[index].rules[i].to = v))}
              />
              {index % 3 === 0 && (
                <>
                  <button
                    className="icon"
                    aria-label="Move earlier"
                    disabled={!i}
                    onClick={() => move(i, -1)}
                  >
                    <ArrowUp />
                  </button>
                  <button
                    className="icon"
                    aria-label="Move later"
                    disabled={i === state.rules.length - 1}
                    onClick={() => move(i, 1)}
                  >
                    <ArrowDown />
                  </button>
                  <button
                    className="icon"
                    aria-label="Delete rule"
                    disabled={state.rules.length === 1}
                    onClick={() => edit((d) => d.states[index].rules.splice(i, 1))}
                  >
                    <Trash2 />
                  </button>
                </>
              )}
            </div>
          ))}
          {index % 3 === 0 ? (
            <div className="rule-heading">
              <button
                className="text-btn"
                disabled={state.rules.length >= 8}
                onClick={() =>
                  edit((d) =>
                    d.states[index].rules.push({
                      when: 'elapsed >= max',
                      to: d.states[(index + 1) % 6].id,
                    }),
                  )
                }
              >
                <Plus />
                Add rule
              </button>
              <details>
                <summary>Condition syntax</summary>
                <p>
                  Combine demand, emergency or clear with !, &amp;&amp;, || and parentheses. Compare
                  current, opposing, elapsed, min or max with integers, e.g.{' '}
                  <code>demand &amp;&amp; opposing &gt;= 3</code>. Use the same state to hold.
                  Emergency and maximum dwell guards take priority after minimum green.
                </p>
              </details>
            </div>
          ) : (
            <p>Clearance edges are locked. Adjust their duration below.</p>
          )}
          <h3>
            Timing and reset <small>seconds</small>
          </h3>
          <div className="timers">
            {(Object.keys(timers) as (keyof typeof timers)[]).map((k) => (
              <label key={k}>
                {timers[k]}
                <input
                  type="number"
                  value={draft[k] || ''}
                  onChange={(e) => edit((d) => (d[k] = Number(e.target.value)))}
                />
              </label>
            ))}
            <div>
              Reset
              <Select
                name="Reset phase"
                value={draft.reset}
                options={Object.fromEntries(
                  [2, 5].map((i) => [draft.states[i].id, draft.states[i].id]),
                )}
                onChange={(v) => edit((d) => (d.reset = v))}
              />
            </div>
          </div>
          {errors
            .filter((e) => e.index === -1)
            .map((e, i) => (
              <p className="R" role="alert" key={i}>
                {e.message}
              </p>
            ))}
          <p>
            Green rules run in adaptive mode. Fixed mode uses the fixed timer. Both respect minimum
            green, priority and clearance. The last valid controller stays live while you edit.
          </p>
        </section>
        <Circuit j={j} />
      </div>
      <section className="panel data-table">
        <header>
          <h2>State table</h2>
          <small>Draft · live phase marked in blue</small>
        </header>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                {['State', 'Phase', 'Q', 'NS / EW', 'Next · D', 'Ordered conditions'].map((a) => (
                  <th key={a}>{a}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {draft.states.map((n, i) => (
                <tr key={i} className={c.phase === i && !c.fault ? 'current' : ''}>
                  <td>
                    <button onClick={() => choose(i)}>{n.id}</button>
                  </td>
                  <td>{n.name}</td>
                  <td>{n.bits}</td>
                  <td>
                    {n.outputs.ns} / {n.outputs.ew}
                  </td>
                  <td>
                    {n.rules.map((r, k) => (
                      <div key={k}>
                        {r.to} · {draft.states.find((p) => p.id === r.to)?.bits}
                      </div>
                    ))}
                  </td>
                  <td>
                    {n.rules.map((r, k) => (
                      <div key={k}>
                        {k + 1}. {r.when}
                      </div>
                    ))}
                    {errors
                      .filter((e) => e.index === i)
                      .map((e, k) => (
                        <div key={k} className="R">
                          {e.message}
                        </div>
                      ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  )
}
