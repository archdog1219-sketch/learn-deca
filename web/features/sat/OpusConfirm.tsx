'use client'

import React from 'react'

export function OpusConfirm({
  title,
  detail,
  onConfirm,
  onCancel,
}: {
  title: string
  detail?: string
  onConfirm: () => void
  onCancel: () => void
}) {
  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-label="Use Claude Opus"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4"
    >
      <div className="max-w-sm space-y-3 rounded-lg bg-[var(--background,#fff)] p-5 shadow-xl">
        <p className="font-medium">{title}</p>
        <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
          Opus is the most capable model and uses noticeably more of your Claude usage.
        </p>
        {detail && <p className="text-sm text-[var(--muted-foreground,#6b7280)]">{detail}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onCancel} className="rounded-md border px-3 py-2 text-sm">
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className="rounded-md bg-[var(--primary,#2563eb)] px-3 py-2 text-sm text-white"
          >
            Continue with Opus
          </button>
        </div>
      </div>
    </div>
  )
}
