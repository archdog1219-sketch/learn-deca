'use client'

import React, { useEffect, useState } from 'react'
import { SatApiError, satApi } from '../api'
import type { SkillRow } from '../types'

/** Grow the bank: the tutor writes new exam-style questions in an area you choose. They are checked and labelled AI-made. */
export function BankGenerator({ onAdded }: { onAdded?: () => void }) {
  const [areas, setAreas] = useState<SkillRow[]>([])
  const [area, setArea] = useState('')
  const [n, setN] = useState(5)
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    satApi
      .skillMap()
      .then(r => {
        const rows = r?.skills ?? []
        setAreas(rows)
        setArea(a => a || rows[0]?.id || '')
      })
      .catch(() => setAreas([]))
  }, [])

  const make = async () => {
    setBusy(true)
    setError(null)
    setNote(null)
    try {
      const out = await satApi.generateQuestions(area, n)
      setNote(
        out.added > 0
          ? `Added ${out.added} new ${out.added === 1 ? 'question' : 'questions'}.${out.problems.length ? ` ${out.problems.length} the tutor wrote were thrown out because they were broken or repeats.` : ''}`
          : 'Nothing new was added. Try again or pick another area.'
      )
      onAdded?.()
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-label="Make more questions" className="space-y-3 rounded-lg border bg-[var(--card)] p-4">
      <h2 className="text-lg font-semibold">Make more questions</h2>
      <p className="max-w-[64ch] text-sm text-[var(--muted-foreground,#6b7280)]">
        Running out of fresh questions? Your tutor writes new ones in the style of the exam, with the reason for each answer. They are labelled <b>AI-made</b>, so you always know they are not official exam questions. Spot a bad one while practising and you can remove it.
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1 text-sm">
          <span className="block font-medium">Exam area</span>
          <select value={area} onChange={e => setArea(e.target.value)} className="rounded-md border bg-transparent px-3 py-2">
            {areas.map(a => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1 text-sm">
          <span className="block font-medium">How many</span>
          <select value={n} onChange={e => setN(Number(e.target.value))} className="rounded-md border bg-transparent px-3 py-2">
            {[3, 5, 8, 10].map(v => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <button type="button" disabled={busy || !area} onClick={() => void make()} className="rounded-md bg-[var(--primary)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50">
          {busy ? 'Writing questions… about 30 seconds' : 'Make questions'}
        </button>
      </div>
      {note && <p role="status" className="text-sm font-medium">{note}</p>}
      {error && (
        <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
          {error}
        </p>
      )}
    </section>
  )
}
