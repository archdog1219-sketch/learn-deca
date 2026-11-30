'use client'

import React, { useEffect, useState } from 'react'
import Link from 'next/link'
import { satApi } from './api'

/** The nav link to the review queue, with how many missed questions are waiting. */
export function ReviewLink() {
  const [open, setOpen] = useState(0)
  useEffect(() => {
    let alive = true
    Promise.resolve(satApi.reviewSummary())
      .then(r => alive && setOpen(r?.open ?? 0))
      .catch(() => undefined)
    return () => {
      alive = false
    }
  }, [])
  return <Link href="/sat/review">{open > 0 ? `Review misses (${open})` : 'Review misses'}</Link>
}
