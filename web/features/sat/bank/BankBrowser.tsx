'use client'

import React, { useCallback, useEffect, useState } from 'react'
import { SatApiError, satApi } from '../api'
import type { PublicQuestion, SkillRow } from '../types'

const PAGE = 15
const plain = (s: string) => s.replace(/[$*_`#]/g, '').replace(/\s+/g, ' ').trim()

/** Look through everything in your bank: filter by exam area, official-style or AI-made, or search the words. AI-made questions can be removed here. */
export function BankBrowser({ refreshKey = 0 }: { refreshKey?: number }) {
  const [areas, setAreas] = useState<SkillRow[]>([])
  const [skill, setSkill] = useState('')
  const [source, setSource] = useState('')
  const [text, setText] = useState('')
  const [query, setQuery] = useState('')
  const [items, setItems] = useState<PublicQuestion[]>([])
  const [total, setTotal] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.resolve(satApi.skillMap()).then(r => setAreas(r?.skills ?? [])).catch(() => undefined)
  }, [])
  useEffect(() => {
    const t = setTimeout(() => setQuery(text), 300)
    return () => clearTimeout(t)
  }, [text])

  const load = useCallback(
    async (offset: number) => {
      setLoading(true)
      setError(null)
      try {
        const r = await satApi.browseBank({ skill_id: skill, source, q: query, offset, limit: PAGE })
        setTotal(r.total)
        setItems(prev => (offset === 0 ? r.items : [...prev, ...r.items]))
      } catch (e) {
        setError(e instanceof SatApiError ? e.hint : (e as Error).message)
      } finally {
        setLoading(false)
      }
    },
    [skill, source, query]
  )
  useEffect(() => {
    void load(0)
  }, [load, refreshKey])

  const remove = async (id: string) => {
    setItems(prev => prev.filter(i => i.id !== id))
    setTotal(t => Math.max(0, t - 1))
    try {
      await satApi.removeQuestion(id)
    } catch {
      void load(0)
    }
  }
  const areaName = (id: string) => areas.find(a => a.id === id)?.name ?? id

  return (
    <section aria-label="Browse your bank" className="space-y-3 rounded-lg border bg-[var(--card)] p-4">
      <h2 className="text-lg font-semibold">What is in your bank</h2>
      <div className="flex flex-wrap items-end gap-3 text-sm">
        <label className="space-y-1">
          <span className="block font-medium">Exam area</span>
          <select value={skill} onChange={e => setSkill(e.target.value)} className="rounded-md border bg-transparent px-3 py-2">
            <option value="">All areas</option>
            {areas.map(a => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
        </label>
        <label className="space-y-1">
          <span className="block font-medium">Kind</span>
          <select value={source} onChange={e => setSource(e.target.value)} className="rounded-md border bg-transparent px-3 py-2">
            <option value="">All</option>
            <option value="official">From sample exams</option>
            <option value="ai">AI-made</option>
          </select>
        </label>
        <label className="min-w-[14rem] flex-1 space-y-1">
          <span className="block font-medium">Search the words</span>
          <input value={text} onChange={e => setText(e.target.value)} placeholder="for example: current ratio" className="w-full rounded-md border bg-transparent px-3 py-2" />
        </label>
      </div>
      <p role="status" className="text-sm text-[var(--muted-foreground,#6b7280)]">{loading && items.length === 0 ? 'Looking…' : `${total} ${total === 1 ? 'question' : 'questions'}`}</p>
      {error && <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">{error}</p>}
      <ul aria-label="Questions in your bank" className="divide-y">
        {items.map(q => (
          <li key={q.id} className="flex flex-wrap items-start justify-between gap-3 py-2 text-sm">
            <div className="min-w-0 flex-1">
              <p className="line-clamp-2">{plain(q.stem_latex) || 'A question shown as a picture'}</p>
              <p className="text-xs text-[var(--muted-foreground,#6b7280)]">
                {areaName(q.skill_id)}
                {q.difficulty ? ` · ${q.difficulty}` : ''}
                {q.generated ? ' · AI-made' : ''}
              </p>
            </div>
            {q.generated && (
              <button type="button" onClick={() => void remove(q.id)} className="rounded-md border px-2 py-1 text-xs" aria-label={`Remove AI-made question: ${plain(q.stem_latex).slice(0, 40)}`}>
                Remove
              </button>
            )}
          </li>
        ))}
      </ul>
      {items.length < total && (
        <button type="button" disabled={loading} onClick={() => void load(items.length)} className="rounded-md border px-3 py-2 text-sm">
          Show more
        </button>
      )}
    </section>
  )
}
