'use client'

import React, { useEffect, useState } from 'react'
import { satApi } from '../api'
import type { SkillRow } from '../types'

export function SkillMapView() {
  const [rows, setRows] = useState<SkillRow[] | null>(null)
  useEffect(() => {
    satApi
      .skillMap()
      .then(r => setRows(r?.skills ?? []))
      .catch(() => setRows([]))
  }, [])
  if (rows === null) return <p className="text-sm">Loading your skills…</p>
  const domains = [...new Set(rows.map(r => r.domain))]
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {domains.map(domain => (
        <section key={domain} className="space-y-2">
          <h3 className="text-sm font-semibold">{domain}</h3>
          <ul className="space-y-1">
            {rows
              .filter(r => r.domain === domain)
              .map(r => (
                <li key={r.id} className="text-sm">
                  <div className="flex justify-between gap-2">
                    <span>{r.name}</span>
                    <span className="tabular-nums text-[var(--muted-foreground,#6b7280)]">
                      {r.n ? `${Math.round(r.accuracy * 100)}%` : 'no data'}
                    </span>
                  </div>
                  <div className="h-1.5 rounded bg-[var(--muted,#e5e7eb)]">
                    <div
                      className="h-1.5 rounded bg-[var(--primary,#2563eb)]"
                      style={{ width: `${r.n ? Math.round(r.accuracy * 100) : 0}%` }}
                    />
                  </div>
                </li>
              ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
