import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Ambulance,
  BookOpen,
  CirclePlay,
  X,
  Building2,
  CarFront,
  CheckCheck,
  CircleHelp,
  Clock3,
  Gauge,
  ListFilter,
  Pause,
  Play,
  Plus,
  RotateCcw,
  ShieldCheck,
  SkipForward,
  Timer,
  TriangleAlert,
  Workflow,
} from 'lucide-react'
import type { Action, Dir, Mode, Preset } from '../engine/types'
import { stats } from '../engine/network'
import { CityMap } from '../render/CityMap'
import { Inspector } from '../views/Inspector'
import { Trace, Events, Entry } from '../views/Trace'
import { Dialog, Select } from './controls'
import { advance, accumulate, clock, enqueue, label, liveStart, presets, restart } from './session'

import { chapter, chapters, demoEvents } from './demo'
import { Studio } from '../views/Studio'
import { GitFork } from 'lucide-react'
const navigation = [
  { name: 'City', icon: Building2 },
  { name: 'FSM Studio', icon: GitFork },
] as const
type Page = (typeof navigation)[number]['name']
type Panel = 'log' | 'help' | 'fault' | 'metrics' | null
const directions = { N: 'North', S: 'South', E: 'East', W: 'West' }

export function App() {
  const [page, setPage] = useState<Page>('City')
  const [s, setSession] = useState(liveStart)
  const [running, setRunning] = useState(
    () => !window.matchMedia('(prefers-reduced-motion: reduce)').matches,
  )
  const [speed, setSpeed] = useState(1)
  const [selected, onSelect] = useState(0)
  const [dir, setDir] = useState<Dir>('W')
  const [dialog, show] = useState<Panel>(null)
  const remainder = useRef(0)
  const progress = useCallback(() => (running ? remainder.current / 1000 : 1), [running])
  const { world, pending, log, trace, definition } = s
  const { metrics: m, tick } = world,
    summary = stats(world),
    j = world.junctions[selected]
  const mode = pending.findLast((e) => e.kind === 'mode')?.mode ?? world.mode

  const [guide, setGuide] = useState(false)
  const [clearance, setClearance] = useState<number | null>(null)
  const [autoStep, setAutoStep] = useState(false)

  function startDemo() {
    setPage('City')
    onSelect(0)
    setSpeed(1)
    setDir('W')
    setClearance(null)
    setAutoStep(false)
    setSession(restart())
    setGuide(true)
    remainder.current = 0
    setRunning(true)
  }
  function stopDemo() {
    setGuide(false)
    setAutoStep(false)
    setSpeed(1)
  }
  const currentChapter = chapter(tick)
  const phase = world.junctions[0].control.phase
  useEffect(() => {
    if (!guide) return
    if (currentChapter === 2 && clearance === null && phase % 3 === 1) {
      setClearance(tick)
      setRunning(false)
      setAutoStep(true)
    }
    if (currentChapter === 3 && tick === 45) setSpeed(2)
    if (tick === 101) setPage('FSM Studio')
    if (tick >= 125) {
      setRunning(false)
      setGuide(false)
      setSpeed(1)
    }
  }, [guide, tick, currentChapter, phase, clearance])

  useEffect(() => {
    if (!autoStep || clearance === null) return
    if (tick >= clearance + 3) {
      setAutoStep(false)
      setSession((before) => advance(demoEvents(before)))
      setRunning(true)
      return
    }
    const id = window.setTimeout(
      () => {
        if (document.hidden) {
          setAutoStep(false)
          return
        }
        setSession((before) => advance(demoEvents(before)))
        remainder.current = 0
      },
      tick === clearance ? 3000 : 1400,
    )
    return () => clearTimeout(id)
  }, [autoStep, tick, clearance])

  useEffect(() => {
    if (!running) return
    let frame = 0,
      last = performance.now()
    const resetTime = () => {
      last = performance.now()
    }
    function loop(now: number) {
      if (!document.hidden) {
        const slice = accumulate(remainder.current, Math.max(0, now - last), speed)
        remainder.current = slice.remainder
        if (slice.ticks)
          setSession((before) => {
            let after = before
            for (let t = 0; t < slice.ticks; t++) after = advance(guide ? demoEvents(after) : after)
            return after
          })
      }
      last = now
      frame = requestAnimationFrame(loop)
    }
    document.addEventListener('visibilitychange', resetTime)
    frame = requestAnimationFrame(loop)
    return () => {
      cancelAnimationFrame(frame)
      document.removeEventListener('visibilitychange', resetTime)
    }
  }, [running, speed, guide])

  function toggle() {
    setAutoStep(false)
    if (!running) {
      setSession((before) => advance(guide ? demoEvents(before) : before))
      remainder.current = 0
    }
    setRunning(!running)
  }
  function singleStep() {
    setAutoStep(false)
    setRunning(false)
    remainder.current = 0
    setSession((before) => advance(guide ? demoEvents(before) : before))
  }
  function reset(preset: Preset = world.preset, run = false) {
    remainder.current = 0
    if (guide) stopDemo()
    setRunning(run)
    setSession(restart(preset, mode, definition))
  }
  function send(action: Action) {
    setSession((before) => enqueue(before, action))
    show(null)
  }
  function changeMode(mode: Mode) {
    send({ kind: 'mode', mode })
  }
  function arrival(ambulance = false) {
    send({ kind: 'arrival', junction: selected, count: ambulance ? 1 : 5, dir, ambulance })
  }

  return (
    <div className="app">
      <div className="mast">
        <div className="brand">
          <img src="./gridline.svg" width="32" height="32" alt="" />
          Gridline
        </div>
        <nav aria-label="Workspace">
          {navigation.map(({ name, icon: Icon }) => (
            <button
              key={name}
              aria-current={page === name ? 'page' : undefined}
              onClick={() => setPage(name)}
            >
              <Icon />
              {name}
            </button>
          ))}
        </nav>
        <div className="tools">
          <button className="tour" onClick={guide ? stopDemo : startDemo}>
            <CirclePlay />
            {guide ? 'End demo' : 'Guided demo'}
          </button>
          <button
            className="icon help"
            title="Quick guide"
            aria-label="Quick guide"
            onClick={() => show('help')}
          >
            <CircleHelp />
          </button>
        </div>
      </div>
      <div className="toolbar">
        <div className="playback">
          <button className="primary run" onClick={toggle}>
            {running ? <Pause fill="currentColor" /> : <Play fill="currentColor" />}
            {running ? 'Pause' : 'Run'}
          </button>
          <button onClick={singleStep} title="Pause and advance one second">
            <SkipForward />
            Step
          </button>
          <button onClick={() => reset()}>
            <RotateCcw />
            Reset
          </button>
        </div>
        <div className="segmented" role="group" aria-label="Playback speed">
          {[0.5, 1, 2, 4].map((v) => (
            <button key={v} aria-pressed={speed === v} onClick={() => setSpeed(v)}>
              {v}×
            </button>
          ))}
        </div>
        <div className="clock">
          <span className={running ? 'status-dot' : 'status-dot off'} />
          <time aria-label="Simulation clock">{clock(tick)}</time>
        </div>
        <div className="scenario">
          <span>Scenario</span>
          <Select
            name="Scenario"
            options={presets}
            icon={<ListFilter />}
            value={world.preset}
            onChange={(v) => {
              onSelect(0)
              setPage('City')
              reset(v, true)
            }}
          />
        </div>
      </div>
      {guide && (
        <aside className="guide">
          <CirclePlay />
          <strong>
            {currentChapter + 1}/6 · {chapters[currentChapter][0]}
          </strong>
          <span>
            {autoStep
              ? 'Paused for clearance. Stepping through the next three clock edges.'
              : chapters[currentChapter][1]}
          </span>
          <button className="text-btn" onClick={stopDemo}>
            End demo <X />
          </button>
        </aside>
      )}
      {pending.length > 0 && (
        <div className="notice">
          {pending.length} {pending.length === 1 ? 'change' : 'changes'} queued for tick {tick + 1}
          {!running && ' · Run or step to apply'}
        </div>
      )}
      {page === 'City' && (
        <main className="workspace">
          <section className="panel city-map" aria-label="Traffic network">
            <div className="map-canvas">
              <CityMap world={world} selected={selected} onSelect={onSelect} progress={progress} />
              <div className="injection">
                <Select name="Approach from" options={directions} value={dir} onChange={setDir} />
                <button
                  onClick={() => arrival()}
                  title={'Add five vehicles from the ' + directions[dir].toLowerCase()}
                >
                  <Plus />
                  Traffic
                </button>
                <button className="ambulance" onClick={() => arrival(true)}>
                  <Ambulance />
                  Ambulance
                </button>
                <button
                  title="Fault injection"
                  aria-label="Fault injection"
                  onClick={() => show('fault')}
                >
                  <TriangleAlert />
                  <span>Fault</span>
                </button>
              </div>
              {j.requests.length > 0 && (
                <button
                  className="priority"
                  onClick={() => send({ kind: 'cancel', id: j.requests[0].id })}
                >
                  Ambulance #{j.requests[0].id} · Cancel priority
                </button>
              )}
            </div>
            <button
              className="stats"
              onClick={() => show('metrics')}
              aria-label="Network metrics and definitions"
            >
              {[
                { name: 'Queued', value: m.queued, icon: CarFront },
                { name: 'Completed', value: m.completed, icon: CheckCheck },
                {
                  name: 'Avg. wait',
                  value: summary.meanWait?.toFixed(1) ?? '—',
                  unit: 's',
                  icon: Timer,
                },
                {
                  name: 'Throughput',
                  value: summary.throughput.toFixed(1),
                  unit: '/min',
                  icon: Gauge,
                },
                { name: 'Conflicts', value: m.violations, icon: ShieldCheck },
              ].map(({ name, value, icon: Icon, unit }) => (
                <span className="stat" key={name}>
                  <span>
                    <Icon />
                    {name}
                  </span>
                  <b>
                    {value}
                    <small>{unit}</small>
                  </b>
                </span>
              ))}
            </button>
          </section>
          <Inspector
            j={j}
            mode={mode}
            def={definition}
            onMode={changeMode}
            recover={() => send({ kind: 'fault', junction: selected, injection: 'recover' })}
          />
          <Trace trace={trace} selected={selected} />
          <Events log={log} showAll={() => show('log')} />
        </main>
      )}
      {page === 'FSM Studio' && (
        <Studio
          world={world}
          active={definition}
          selected={selected}
          onSelect={onSelect}
          apply={(d) => {
            if (guide) stopDemo()
            setRunning(false)
            remainder.current = 0
            setSession(restart(world.preset, mode, d))
          }}
        />
      )}
      {dialog === 'help' && (
        <Dialog title="Quick guide" onClose={() => show(null)}>
          <h3>
            <Workflow /> Follow one intersection
          </h3>
          <p>
            Select a junction in the city. Its controller gives one direction a green light, then
            holds yellow and all red before traffic can cross the other way. NS means north–south
            and EW means east–west.
          </p>
          <h3>
            <Clock3 /> Step through the logic
          </h3>
          <p>
            Each step is one simulated second. Q is the current state in binary. D predicts the next
            state if the sampled inputs hold. The clock trace shows the rising edge of each sample.
          </p>
          <h3>
            <BookOpen /> Try an experiment
          </h3>
          <p>
            Choose an approach and add five cars or dispatch an ambulance. All changes take effect
            at the next clock edge. Reset returns the scenario to its initial seed. The opening view
            has already simulated 28 seconds of mixed traffic.
          </p>
          <p>All traffic is synthetic. This educational model cannot operate real signals.</p>
        </Dialog>
      )}
      {dialog === 'log' && (
        <Dialog title="Recent events" onClose={() => show(null)}>
          {log.map((e, i) => (
            <Entry e={e} key={i} />
          ))}
        </Dialog>
      )}
      {dialog === 'metrics' && (
        <Dialog title="Network metrics" onClose={() => show(null)}>
          <p>
            {m.arrivals} arrivals · {m.admitted} admitted · {world.pending.length} pending outside
            the network · {summary.unfinished} unfinished.
          </p>
          <p>
            Queued counts stopped vehicles on roads at the end of the tick. The network mean is{' '}
            {summary.meanQueue.toFixed(1)} vehicles, with a peak of {m.peak}.
          </p>
          <p>
            {m.completed} trips reached their destination. Throughput counts completions per
            simulated minute. Average wait counts stopped seconds per completed trip. All admitted
            vehicles have accumulated {m.totalWait.toFixed(1)} s of wait.
          </p>
          <p>
            The guard saw {m.attempts} conflicting green proposals. There were {m.violations}{' '}
            effective signal, occupancy or admission violations.
          </p>
          {m.emergencies.map((e) => (
            <p key={e.id}>
              Ambulance #{e.id} ·{' '}
              {e.exit === null ? 'Unfinished' : e.exit - e.spawn + ' s from dispatch to exit'}
            </p>
          ))}
        </Dialog>
      )}
      {dialog === 'fault' && (
        <Dialog title={'Fault injection · ' + label(selected)} onClose={() => show(null)}>
          <p>
            These faults latch both signals red. Use Recover in the controller to restart from
            clearance.
          </p>
          <div className="actions">
            {(['illegal', 'conflict', 'occupied'] as const).map((injection, i) => (
              <button
                key={injection}
                onClick={() => send({ kind: 'fault', junction: selected, injection })}
              >
                {['Illegal register', 'Conflicting greens', 'Zone timeout'][i]}
              </button>
            ))}
          </div>
          <p>
            An NS detector failure changes demand sensing while leaving the safety guard active.
          </p>
          <div className="actions">
            {(['on', 'off', 'normal'] as const).map((detector) => (
              <button
                key={detector}
                onClick={() => send({ kind: 'detector', junction: selected, detector })}
              >
                {detector === 'normal' ? 'Restore detector' : 'Stuck ' + detector}
              </button>
            ))}
          </div>
        </Dialog>
      )}
    </div>
  )
}
