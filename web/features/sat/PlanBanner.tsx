'use client'

import React, { useEffect, useState } from 'react'
import Link from 'next/link'
import { satApi } from './api'

/** Tells the student when their AI plan has run out, and that a free helper is keeping the tutor going (or how to set one up). */
export function PlanBanner() {
  const [s, setS] = useState<{ limit_active: boolean; seconds_left: number; helper_set: boolean } | null>(null)
  useEffect(() => {
    let alive = true
    const poll = () => satApi.planStatus().then(r => alive && setS(r)).catch(() => undefined)
    void poll()
    const t = setInterval(poll, 30000)
    return () => {
      alive = false
      clearInterval(t)
    }
  }, [])
  if (!s?.limit_active) return null
  return (
    <p role="status" className="mb-4 rounded-md border border-amber-500/40 bg-amber-500/10 p-3 text-sm">
      {s.helper_set ? (
        <>Your AI plan has run out for now, so your free helper model is answering. Hints and explanations may be simpler. Your plan is tried again in about {Math.max(1, Math.round(s.seconds_left / 60))} minutes.</>
      ) : (
        <>
          Your AI plan has run out for now. <Link href="/sat/settings" className="underline">Set up a free helper model</Link> to keep studying until it resets.
        </>
      )}
    </p>
  )
}
