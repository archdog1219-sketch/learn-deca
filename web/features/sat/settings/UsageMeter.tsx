'use client'

import React, { useEffect, useState } from 'react'
import { satApi } from '../api'
import type { UsageTotals } from '../types'

export function formatTokens(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (n >= 1000) return `${(n / 1000).toFixed(1)}k`
  return String(n)
}

/** Tokens used per model so far. These are estimates (about four characters per token). */
export function UsageMeter({ compact = false }: { compact?: boolean } = {}) {
  const [usage, setUsage] = useState<UsageTotals | null>(null)
  useEffect(() => {
    Promise.resolve(satApi.usage())
      .then(u => setUsage(u ?? {}))
      .catch(() => setUsage({}))
  }, [])
  if (usage === null) return null
  const models = Object.entries(usage)
  if (compact && models.length) {
    const calls = models.reduce((a, [, u]) => a + u.calls, 0)
    const tokens = models.reduce((a, [, u]) => a + u.input + u.output, 0)
    return <p className="text-xs text-[var(--muted-foreground,#6b7280)]" title="Estimated. Full details are under Your AI.">{`AI help so far: ${calls} ${calls === 1 ? 'request' : 'requests'}, about ${formatTokens(tokens)} tokens`}</p>
  }
  if (!models.length) return <p className="text-xs text-[var(--muted-foreground,#6b7280)]">No usage yet</p>
  return (
    <ul className="space-y-0.5 text-xs text-[var(--muted-foreground,#6b7280)]" aria-label="Model usage">
      {models.map(([model, u]) => (
        <li key={model}>
          {`${model}: ${u.calls} call${u.calls === 1 ? '' : 's'}, ${formatTokens(u.input + u.output)} tokens`}
        </li>
      ))}
    </ul>
  )
}
