'use client'

import React from 'react'
import type { PracticeTrack } from '../types'
import { useCluster } from '../useCluster'

export function TrackSetup({ onStart }: { onStart: (track: PracticeTrack) => void }) {
  const cluster = useCluster()
  const CHOICES: { track: PracticeTrack; title: string; blurb: string }[] = [
    { track: 'finance', title: `Study ${cluster}`, blurb: `The exam areas for your cluster, including any found in the questions you imported.` },
    { track: 'core', title: 'Study business foundations', blurb: 'Professional Development, Emotional Intelligence, Communication, Customer Relations, Operations and more.' },
    { track: 'mixed', title: 'Study everything', blurb: `The whole ${cluster} exam: your cluster's areas first, then the foundations.` },
  ]
  return (
    <section aria-label="Choose what to practice" className="space-y-4">
      <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
        Pick a path. You&apos;ll work through each exam area one at a time, take a checkpoint after every few areas, and
        finish each group with a test.
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        {CHOICES.map(c => (
          <button
            key={c.track}
            type="button"
            onClick={() => onStart(c.track)}
            className="space-y-1 rounded-xl border p-4 text-left shadow-sm transition hover:border-[var(--primary,#2563eb)]"
          >
            <span className="block text-lg font-semibold">{c.title}</span>
            <span className="block text-sm text-[var(--muted-foreground,#6b7280)]">{c.blurb}</span>
          </button>
        ))}
      </div>
    </section>
  )
}
