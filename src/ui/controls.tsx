import { ChevronDown, X } from 'lucide-react'
import { useEffect, useRef, type ReactNode } from 'react'
import type { World } from '../engine/types'
import { label } from './session'

export function Select<T extends string>({
  name,
  value,
  options,
  onChange,
  icon,
}: {
  name: string
  value: T
  options: Record<T, string>
  onChange: (v: T) => void
  icon?: ReactNode
}) {
  return (
    <label className="select">
      {icon}
      <select value={value} aria-label={name} onChange={(e) => onChange(e.target.value as T)}>
        {Object.entries(options).map(([v, t]) => (
          <option key={v} value={v}>
            {String(t)}
          </option>
        ))}
      </select>
      <ChevronDown size={14} />
    </label>
  )
}

export function JunctionSelect({
  world,
  selected,
  onSelect,
}: {
  world: World
  selected: number
  onSelect: (v: number) => void
}) {
  return (
    <Select
      name="Intersection"
      value={String(selected)}
      options={Object.fromEntries(world.junctions.map((j) => [j.id, label(j.id)]))}
      onChange={(v) => onSelect(+v)}
    />
  )
}

export function Dialog({
  title,
  children,
  onClose,
}: {
  title: string
  children: ReactNode
  onClose: () => void
}) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => {
    const d = ref.current!
    d.showModal()
    return () => d.close()
  }, [])
  return (
    <dialog
      aria-label={title}
      ref={ref}
      onCancel={onClose}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="dialog-content">
        <header>
          <h2>{title}</h2>
          <button className="icon" aria-label="Close" onClick={onClose}>
            <X />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  )
}

export function download(name: string, content: string, type = 'text/csv') {
  const link = document.createElement('a')
  const url = URL.createObjectURL(new Blob([content], { type }))
  link.href = url
  link.download = name
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
