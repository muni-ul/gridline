import { useLayoutEffect, useRef, useState } from 'react'
import { Minus, Plus, Scan } from 'lucide-react'
import type { World } from '../engine/types'
import { project } from './projection'
import { district } from './district'
import { traffic } from './traffic'
import './city-map.css'

type Props = {
  world: World
  selected: number
  onSelect?: (id: number) => void
  compact?: boolean
  progress?: () => number
}

const home = { x: 0, y: 0, zoom: 1 }

export function CityMap({ world, selected, onSelect, compact, progress }: Props) {
  const map = useRef<HTMLDivElement>(null)
  const background = useRef<HTMLCanvasElement>(null)
  const foreground = useRef<HTMLCanvasElement>(null)
  const [{ w, h }, size] = useState({ w: 0, h: 0 })
  const [camera, setCamera] = useState(home)
  const anchor = useRef<{ dx: number; dy: number } | null>(null)
  const layout = world.junctions.map((j) => [j.x, j.y].join(',')).join('|')
  const cacheKey = useRef('')
  const single = world.junctions.length === 1
  // Keep the four crossings within reach on wide screens and portrait displays.
  const fit = single ? Math.min(w / 515, h / 290) : Math.min(w / 740, h / 495)
  const k = fit * camera.zoom
  const x = w / 2 + camera.x,
    y = h * 0.52 + camera.y
  const bw = single ? 1080 : 1620,
    bh = single ? 750 : 1040
  const interactive = !compact && Boolean(onSelect)

  useLayoutEffect(() => {
    const el = map.current!
    const observer = new ResizeObserver(([entry]) => {
      const { width, height } = entry.contentRect
      size({ w: Math.round(width), h: Math.round(height) })
      setCamera(home)
    })
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  useLayoutEffect(() => {
    if (!k || cacheKey.current === layout) return
    const el = background.current!
    const ratio = compact ? 0.9 : 1.65
    el.width = Math.round(bw * ratio)
    el.height = Math.round(bh * ratio)
    const ctx = el.getContext('2d', { alpha: false })!
    ctx.setTransform(ratio, 0, 0, ratio, el.width / 2, el.height / 2)
    district(ctx, world.junctions)
    cacheKey.current = layout
  }, [world.junctions, bw, bh, layout, k, compact])

  useLayoutEffect(() => {
    if (!k) return
    const el = foreground.current!
    const ratio = Math.min(2, Math.max(window.devicePixelRatio, 1.4))
    if (el.width !== Math.round(w * ratio) || el.height !== Math.round(h * ratio)) {
      el.width = Math.round(w * ratio)
      el.height = Math.round(h * ratio)
    }
    const ctx = el.getContext('2d')!
    let raf = 0,
      previous = -1
    const frame = () => {
      const elapsed = Math.min(1, Math.max(0, progress?.() ?? 1))
      // The clock can wrap before React commits the next snapshot. Finish this path once.
      const fraction = elapsed < previous ? 1 : elapsed
      if (fraction !== previous) {
        ctx.resetTransform()
        ctx.clearRect(0, 0, el.width, el.height)
        ctx.setTransform(k * ratio, 0, 0, k * ratio, x * ratio, y * ratio)
        traffic(ctx, world, selected, fraction, k)
        previous = fraction
      }
      if (progress && fraction < 1) raf = requestAnimationFrame(frame)
    }
    frame()
    return () => cancelAnimationFrame(raf)
  }, [x, y, w, h, k, selected, world, progress])

  function move(dx: number, dy: number, zoom = camera.zoom) {
    const maxX = (w * (zoom - 1)) / 2,
      maxY = (h * (zoom - 1)) / 2
    setCamera({
      x: Math.max(-maxX, Math.min(maxX, dx)),
      y: Math.max(-maxY, Math.min(maxY, dy)),
      zoom,
    })
  }

  function zoom(multiplier: number) {
    const z = Math.max(1, Math.min(3, camera.zoom * multiplier))
    move((camera.x * z) / camera.zoom, (camera.y * z) / camera.zoom, z)
  }

  return (
    <div
      className="city-canvas"
      ref={map}
      role="group"
      aria-label="City map"
      data-zoomed={camera.zoom > 1}
      onPointerDown={(e) => {
        if (
          !interactive ||
          camera.zoom === 1 ||
          e.button !== 0 ||
          (e.target as HTMLElement).closest('button')
        )
          return
        anchor.current = { dx: e.clientX - camera.x, dy: e.clientY - camera.y }
        e.currentTarget.setPointerCapture(e.pointerId)
      }}
      onPointerMove={(e) => {
        if (anchor.current) move(e.clientX - anchor.current.dx, e.clientY - anchor.current.dy)
      }}
      onLostPointerCapture={() => {
        anchor.current = null
      }}
      onKeyDown={(e) => {
        if (camera.zoom === 1) return
        const dirs: Record<string, number[]> = {
          ArrowUp: [0, 40],
          ArrowDown: [0, -40],
          ArrowLeft: [40, 0],
          ArrowRight: [-40, 0],
        }
        const delta = dirs[e.key]
        if (delta) {
          e.preventDefault()
          move(camera.x + delta[0], camera.y + delta[1])
        }
      }}
    >
      <canvas
        aria-hidden
        ref={background}
        style={{
          width: bw * k,
          height: bh * k,
          left: x - (bw * k) / 2,
          top: y - (bh * k) / 2,
        }}
      />
      <canvas aria-hidden ref={foreground} style={{ width: '100%', height: '100%' }} />
      {interactive &&
        world.junctions.map((j) => {
          const [a, b] = project(j.x, j.y)
          const label = 'J-' + String(j.id + 1).padStart(2, '0')
          const left = a * k + x,
            top = b * k + y
          const dx = Math.min(Math.max(37, k * 47), Math.max(0, left - 26))
          const dy = Math.max(dx < 32 ? 38 : 33, k * 51 + 5)
          return (
            <button
              key={j.id}
              type="button"
              className="city-site"
              aria-label={'Select junction ' + label}
              aria-pressed={selected === j.id}
              onClick={() => onSelect?.(j.id)}
              onFocus={(e) => {
                if (
                  e.currentTarget.matches(':focus-visible') &&
                  (left < 25 + dx || left > w - 30 || top < dy + 22 || top > h - 35)
                )
                  move(-a * k, -b * k)
              }}
              style={{
                left,
                top,
                width: Math.max(44, k * 74),
                height: Math.max(44, k * 53),
              }}
            >
              <span
                style={{
                  transform: 'translate(calc(-50% - ' + dx + 'px),calc(-50% - ' + dy + 'px))',
                }}
              >
                {label}
              </span>
            </button>
          )
        })}
      {interactive && (
        <div className="city-camera">
          <button
            type="button"
            onClick={() => zoom(1.35)}
            aria-label="Zoom in"
            title="Zoom in"
            disabled={camera.zoom >= 3}
          >
            <Plus size={17} />
          </button>
          <button
            type="button"
            onClick={() => zoom(1 / 1.35)}
            aria-label="Zoom out"
            title="Zoom out"
            disabled={camera.zoom <= 1}
          >
            <Minus size={17} />
          </button>
          <button
            type="button"
            onClick={() => setCamera(home)}
            aria-label="Fit city"
            title="Fit city"
          >
            <Scan size={16} />
          </button>
        </div>
      )}
    </div>
  )
}
