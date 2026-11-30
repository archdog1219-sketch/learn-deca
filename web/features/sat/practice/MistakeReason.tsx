'use client'

import React, { useState } from 'react'
import { satApi } from '../api'

/** Mirrors REASONS in learndeca/sat/mistakes.py. */
export const REASON_LABELS: Record<string, string> = {
  misread: 'Misread the question',
  careless: 'Careless slip',
  concept: "Didn't know the concept",
  time: 'Ran out of time',
  guess: 'Guessed',
}

export function MistakeReason({ attemptId }: { attemptId: string }) {
  const [saved, setSaved] = useState<string | null>(null)
  const [failed, setFailed] = useState(false)

  const pick = async (reason: string) => {
    setFailed(false)
    try {
      await satApi.tagMistake(attemptId, reason)
      setSaved(reason)
    } catch {
      setFailed(true)
    }
  }

  if (saved)
    return <p className="text-sm">Saved: {REASON_LABELS[saved]}. You can change it by picking another.</p>
  return (
    <div className="space-y-1">
      <p className="text-sm font-medium">Why did you miss it? (optional)</p>
      <div className="flex flex-wrap gap-2">
        {Object.entries(REASON_LABELS).map(([id, label]) => (
          <button key={id} type="button" onClick={() => void pick(id)} className="rounded-full border px-3 py-1 text-sm">
            {label}
          </button>
        ))}
      </div>
      {failed && <p role="alert" className="text-sm">Couldn’t save that. Try again.</p>}
    </div>
  )
}
