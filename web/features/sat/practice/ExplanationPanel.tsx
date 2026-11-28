'use client'

import React from 'react'
import { SatMath } from '../SatMath'
import type { Explanation } from '../types'

export function ExplanationPanel({ explanation }: { explanation: Explanation }) {
  return (
    <section
      aria-label="Explanation"
      className="space-y-2 rounded-lg border border-[var(--border,#e5e7eb)] bg-[var(--muted,#f9fafb)] p-4"
    >
      <SatMath text={explanation.text} className="text-sm leading-relaxed" />
      <p className="text-xs text-[var(--muted-foreground,#6b7280)]">
        Written by {explanation.model}
        {explanation.cached ? ' (saved)' : ''}
      </p>
    </section>
  )
}
