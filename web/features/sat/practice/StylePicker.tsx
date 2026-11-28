'use client'

import React, { useEffect, useState } from 'react'
import { satApi } from '../api'
import type { SatProfile } from '../types'

/** How explanations are written. Changes tone only, never what is correct. */
export function StylePicker() {
  const [profile, setProfile] = useState<Pick<SatProfile, 'tutor_style' | 'styles'> | null>(null)

  useEffect(() => {
    satApi.profile().then(setProfile).catch(() => setProfile(null))
  }, [])

  if (!profile) return null
  const change = async (style: string) => {
    setProfile({ ...profile, tutor_style: style })
    try {
      await satApi.updateProfile({ tutor_style: style })
    } catch {
      setProfile(profile)
    }
  }
  return (
    <label className="flex flex-wrap items-center gap-2 text-sm">
      <span className="font-medium">Tutor style</span>
      <select
        aria-label="Tutor style"
        value={profile.tutor_style}
        onChange={e => void change(e.target.value)}
        className="rounded-md border bg-transparent px-2 py-1"
      >
        {Object.entries(profile.styles).map(([id, s]) => (
          <option key={id} value={id}>
            {s.label}
          </option>
        ))}
      </select>
      <span className="text-[var(--muted-foreground,#6b7280)]">{profile.styles[profile.tutor_style]?.blurb}</span>
    </label>
  )
}
