'use client'

import React, { useState } from 'react'
import { SatApiError, satApi } from '../api'
import { SatMath } from '../SatMath'

interface Turn {
  role: 'user' | 'assistant'
  content: string
}

/** Follow-up questions to the tutor that wrote the explanation. The transcript lives here, not on the server. */
export function ExplanationChat({
  questionId,
  answer,
  explanation,
}: {
  questionId: string
  answer: string
  explanation: string
}) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const send = async () => {
    const message = draft.trim()
    if (!message || busy) return
    setBusy(true)
    setError(null)
    try {
      const reply = await satApi.chat({
        question_id: questionId,
        answer,
        explanation,
        history: turns,
        message,
      })
      setTurns([...turns, { role: 'user', content: message }, { role: 'assistant', content: reply.text }])
      setDraft('')
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section aria-label="Ask about this explanation" className="space-y-3 rounded-lg border p-4">
      <h3 className="text-sm font-medium">Ask the tutor about this explanation</h3>
      {turns.length > 0 && (
        <ul className="space-y-2">
          {turns.map((t, i) => (
            <li
              key={i}
              className={`rounded-md p-3 text-sm ${
                t.role === 'user' ? 'ml-8 bg-[var(--primary,#2563eb)]/10' : 'mr-8 bg-[var(--muted,#f3f4f6)]'
              }`}
            >
              {t.role === 'user' ? t.content : <SatMath text={t.content} className="leading-relaxed" />}
            </li>
          ))}
        </ul>
      )}
      {error && (
        <p role="alert" className="text-sm text-red-600 dark:text-red-400">
          {error}
        </p>
      )}
      <form
        className="flex items-end gap-2"
        onSubmit={e => {
          e.preventDefault()
          void send()
        }}
      >
        <textarea
          aria-label="Ask a follow-up question"
          value={draft}
          rows={2}
          disabled={busy}
          onChange={e => setDraft(e.target.value)}
          onKeyDown={e => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              void send()
            }
          }}
          placeholder="e.g. Why can't I just add instead?"
          className="flex-1 rounded-md border border-[var(--border,#d1d5db)] bg-transparent px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={busy || !draft.trim()}
          className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {busy ? 'Thinking…' : 'Send'}
        </button>
      </form>
    </section>
  )
}
