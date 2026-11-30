'use client'

import React, { useEffect, useState } from 'react'
import { SatApiError, satApi } from '../api'
import type { AuthMode, Routing } from '../types'

type Alias = 'haiku' | 'sonnet' | 'opus'
const ALIASES: Alias[] = ['haiku', 'sonnet', 'opus']
const TIER_HINT: Record<Alias, string> = {
  haiku: 'fastest, lightest on your plan',
  sonnet: 'balanced',
  opus: 'most capable, uses the most',
}
/** What students see for each model size. The names (haiku, sonnet, opus) are the AI company's own, so they stay in small print. */
const TIER_NAME: Record<Alias, string> = { haiku: 'Fast', sonnet: 'Balanced', opus: 'Deepest' }

/** Mirrors DEFAULT_ROUTES in deeptutor/sat/llm.py. Opus tasks ask for confirmation before running. */
const MODE_LABEL: Record<AuthMode, { name: string; help: string }> = {
  claude_code: { name: 'Claude', help: 'Use your own Claude Pro or Max plan. Nothing extra to pay.' },
  chatgpt_cli: { name: 'ChatGPT', help: 'Use your own ChatGPT Plus or Pro plan, through the free Codex app.' },
  grok_cli: { name: 'Grok', help: 'Use your own Grok plan, through the Grok app. Cannot read pictures.' },
  api_key: { name: 'An API key', help: 'Pay per question with a key from Anthropic, OpenAI or another provider.' },
}

const TASKS: { id: string; label: string; fallback: Alias; asksFirst?: boolean }[] = [
  { id: 'explain', label: 'Explanations', fallback: 'haiku' },
  { id: 'hint', label: 'Hints', fallback: 'haiku' },
    { id: 'tutor_chat', label: 'Tutor chat', fallback: 'sonnet' },
    { id: 'import_vision', label: 'Reading scanned pages', fallback: 'sonnet' },
  { id: 'deep_explain', label: 'Deeper explanations', fallback: 'opus', asksFirst: true },
  { id: 'pdf_parse', label: 'Reading question PDFs', fallback: 'opus', asksFirst: true },
]

export function RoutingEditor() {
  const [routing, setRouting] = useState<Routing | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    satApi
      .routing()
      .then(setRouting)
      .catch(e => setError(e instanceof SatApiError ? e.hint : (e as Error).message))
  }, [])

  const save = async (next: Routing) => {
    setError(null)
    try {
      setRouting(await satApi.saveRouting(next))
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    }
  }

  if (!routing) return error ? <p role="alert">{error}</p> : <p className="text-sm">Loading…</p>
  const pinned = routing.pin_all !== null

  const setTask = (id: string, fallback: Alias, value: string) => {
    const per_task = { ...routing.per_task }
    if (value === fallback) delete per_task[id]
    else per_task[id] = value
    void save({ ...routing, per_task })
  }

  return (
    <div className="space-y-6">
      {error && (
        <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
          {error}
        </p>
      )}
      <fieldset className="space-y-2">
        <legend className="font-medium">Which AI should power your tutor?</legend>
        <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
          Learn DECA doesn&apos;t sell AI. It uses an account you already have, so the app itself stays free. Pick the one you have.
        </p>
        {(['claude_code', 'chatgpt_cli', 'grok_cli', 'api_key'] as AuthMode[]).map(mode => (
          <label key={mode} className="flex items-start gap-2 text-sm">
            <input
              type="radio"
              name="auth-mode"
              checked={routing.auth_mode === mode}
              onChange={() => void save({ ...routing, auth_mode: mode })}
              className="mt-1"
            />
            <span>
              <b>{MODE_LABEL[mode].name}</b>
              <span className="block text-[var(--muted-foreground,#6b7280)]">{MODE_LABEL[mode].help}</span>
            </span>
          </label>
        ))}
      </fieldset>

      <details className="space-y-4 rounded border px-4 py-3">
        <summary className="cursor-pointer text-sm font-medium">Advanced: choose a model size for each job</summary>
      <label className="block space-y-1">
        <span className="font-medium">Use one model for everything</span>
        <select
          value={routing.pin_all ?? ''}
          onChange={e => void save({ ...routing, pin_all: e.target.value || null })}
          className="block rounded-md border bg-transparent px-3 py-2 text-sm"
        >
          <option value="">No, choose per task</option>
          {ALIASES.map(a => (
            <option key={a} value={a}>
              {TIER_NAME[a]} ({TIER_HINT[a]})
            </option>
          ))}
        </select>
      </label>

      <table className="w-full text-sm">
        <thead>
          <tr className="text-left">
            <th scope="col">Task</th>
            <th scope="col">Model</th>
          </tr>
        </thead>
        <tbody>
          {TASKS.map(task => (
            <tr key={task.id}>
              <td className="py-1 pr-4">
                {task.label}
                {task.asksFirst && (
                  <span className="ml-2 rounded bg-amber-500/15 px-1.5 py-0.5 text-xs">asks first</span>
                )}
              </td>
              <td>
                <select
                  aria-label={`Model for ${task.label}`}
                  disabled={pinned}
                  value={routing.pin_all ?? routing.per_task[task.id] ?? task.fallback}
                  onChange={e => setTask(task.id, task.fallback, e.target.value)}
                  className="rounded-md border bg-transparent px-2 py-1"
                >
                  {ALIASES.map(a => (
                    <option key={a} value={a}>
                      {TIER_NAME[a]}
                    </option>
                  ))}
                </select>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      <button
        type="button"
        onClick={() => void save({ per_task: {}, pin_all: null, auth_mode: routing.auth_mode })}
        className="rounded-md border px-3 py-2 text-sm"
      >
        Reset to defaults
      </button>
      </details>
    </div>
  )
}
