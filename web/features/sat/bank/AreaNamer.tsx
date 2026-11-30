'use client'

import React, { useCallback, useEffect, useState } from 'react'
import { SatApiError, satApi } from '../api'

type Row = { id: string; name: string; domain: string; questions: number; renamable: boolean }

/** Exam areas that came from your own questions start out named by their two-letter code (for example MP). Give them proper names so you and the tutor can tell them apart. */
export function AreaNamer({ refreshKey = 0 }: { refreshKey?: number }) {
  const [rows, setRows] = useState<Row[]>([])
  const [names, setNames] = useState<Record<string, string>>({})
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState<string | null>(null)

  const load = useCallback(() => {
    Promise.resolve(satApi.areas())
      .then(r => {
        const mine = (r?.areas ?? []).filter(a => a.renamable)
        setRows(mine)
        setNames(Object.fromEntries(mine.map(a => [a.id, a.name])))
      })
      .catch(() => undefined)
  }, [])
  useEffect(load, [load, refreshKey])

  const save = async (id: string) => {
    setError(null)
    setNote(null)
    try {
      await satApi.nameArea(id, names[id] ?? '')
      setNote('Saved.')
      load()
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    }
  }

  if (rows.length === 0) return null
  return (
    <section aria-label="Name your exam areas" className="space-y-3 rounded-lg border bg-[var(--card)] p-4 text-sm">
      <h2 className="text-lg font-semibold">Name your exam areas</h2>
      <p className="max-w-[66ch] text-[var(--muted-foreground,#6b7280)]">
        These areas came from the performance-indicator codes in the questions you imported. The exam does not print their names, so they start as the code. Rename them to what they mean.
      </p>
      <ul className="space-y-2">
        {rows.map(r => (
          <li key={r.id} className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-2">
              <span className="w-10 font-mono text-xs uppercase">{r.id}</span>
              <input
                aria-label={`Name for area ${r.id.toUpperCase()}`}
                value={names[r.id] ?? ''}
                onChange={e => setNames(prev => ({ ...prev, [r.id]: e.target.value }))}
                maxLength={60}
                className="w-64 rounded-md border bg-transparent px-3 py-1.5"
              />
            </label>
            <span className="text-xs text-[var(--muted-foreground,#6b7280)]">{`${r.questions} ${r.questions === 1 ? 'question' : 'questions'}`}</span>
            <button type="button" onClick={() => void save(r.id)} className="rounded-md border px-3 py-1.5">
              Save
            </button>
          </li>
        ))}
      </ul>
      {note && <p role="status">{note}</p>}
      {error && <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3">{error}</p>}
    </section>
  )
}
