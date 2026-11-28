'use client'

import React from 'react'
import type { PracticeTrack } from '../types'

const CHOICES: { track: PracticeTrack; title: string; blurb: string }[] = [
  { track: 'finance', title: 'Study finance', blurb: 'Financial Analysis, Financial-Information Management, Risk Management, Economics and Business Law.' },
  { track: 'core', title: 'Study business foundations', blurb: 'Professional Development, Emotional Intelligence, Communication, Customer Relations, Operations and more.' },
  { track: 'mixed', title: 'Study everything', blurb: 'The whole Finance cluster exam, finance first, then the foundations.' },
]

export function TrackSetup({ onStart }: { onStart: (track: PracticeTrack) => void }) {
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
