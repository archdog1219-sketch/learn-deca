import React from 'react'

/** A calm placeholder while a page's data arrives, so the screen never sits blank. */
export function Loading({ label = 'Loading…' }: { label?: string }) {
  return (
    <div role="status" aria-busy="true" aria-label={label} className="space-y-3">
      <div className="h-6 w-48 animate-pulse rounded bg-[var(--muted,#e5e7eb)]" />
      <div className="h-24 w-full max-w-xl animate-pulse rounded bg-[var(--muted,#e5e7eb)]" />
      <p className="text-sm text-[var(--muted-foreground,#6b7280)]">{label}</p>
    </div>
  )
}
