'use client'

import React from 'react'
import type { AuthMode, SatProfile } from '../types'

interface Props {
  profile: SatProfile
  authMode: AuthMode
  onAuthMode: (mode: AuthMode) => void
  onRecheck: () => void
  onContinue: () => void
}

export function ConnectClaude({ profile, authMode, onAuthMode, onRecheck, onContinue }: Props) {
  const ready = authMode === 'api_key' || profile.claude.logged_in
  return (
    <section className="space-y-4">
      <h2 className="text-lg font-semibold">Connect Claude</h2>
      <fieldset className="space-y-2">
        <legend className="sr-only">How should the tutor reach Claude?</legend>
        <label className="flex items-start gap-2">
          <input type="radio" name="auth" checked={authMode === 'claude_code'} onChange={() => onAuthMode('claude_code')} />
          <span>
            <strong>Claude Code (uses your Claude Pro or Max subscription)</strong>
            <span className="block text-sm text-[var(--muted-foreground,#6b7280)]">
              Install Claude Code, run <code>claude</code> once and sign in. No API billing.
            </span>
          </span>
        </label>
        <label className="flex items-start gap-2">
          <input type="radio" name="auth" checked={authMode === 'api_key'} onChange={() => onAuthMode('api_key')} />
          <span>
            <strong>API key (pay per use)</strong>
            <span className="block text-sm text-[var(--muted-foreground,#6b7280)]">
              Add your Anthropic key under Settings, then come back.
            </span>
          </span>
        </label>
      </fieldset>
      {authMode === 'claude_code' && (
        <p className="text-sm">
          {profile.claude.detail}{' '}
          <button type="button" onClick={onRecheck} className="underline">
            Check again
          </button>
        </p>
      )}
      <button
        type="button"
        disabled={!ready}
        onClick={onContinue}
        className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
      >
        Continue
      </button>
    </section>
  )
}
