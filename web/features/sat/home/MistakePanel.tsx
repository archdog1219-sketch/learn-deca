'use client'

import React, { useEffect, useState } from 'react'
import { satApi } from '../api'
import type { MistakeSummary } from '../types'

export function MistakePanel() {
  const [data, setData] = useState<MistakeSummary | null>(null)
  useEffect(() => {
    satApi.mistakes().then(setData).catch(() => setData(null))
  }, [])
  if (!data) return null
  const rows = Object.entries(data.by_reason).sort((a, b) => b[1] - a[1])
  const max = Math.max(1, ...rows.map(([, n]) => n))
  return (
    <section className="space-y-3">
      <h2 className="text-lg font-semibold">Why you miss questions</h2>
      {rows.length === 0 ? (
        <p className="text-sm">Pick a reason after a missed question and the pattern shows up here.</p>
      ) : (
        <ul className="space-y-2">
          {rows.map(([id, n]) => (
            <li key={id} className="grid grid-cols-[12rem_1fr_2rem] items-center gap-3 text-sm">
              <span>{data.reasons[id] ?? id}</span>
              <span className="h-2 rounded bg-[var(--border,#e5e7eb)]">
                <span className="block h-2 rounded bg-[var(--primary,#2563eb)]" style={{ width: `${(n / max) * 100}%` }} />
              </span>
              <span className="text-right">{n}</span>
            </li>
          ))}
        </ul>
      )}
      {data.untagged > 0 && (
        <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
          {data.untagged} {data.untagged === 1 ? 'miss has' : 'misses have'} no reason yet.
        </p>
      )}
    </section>
  )
}
