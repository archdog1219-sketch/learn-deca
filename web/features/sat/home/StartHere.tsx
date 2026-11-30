'use client'

import React, { useEffect, useState } from 'react'
import Link from 'next/link'
import { useCluster } from '../useCluster'
import { satApi } from '../api'

/** Shown until the first answer: what to do first, so a new student is never left looking at empty bars. */
export function StartHere() {
  const cluster = useCluster()
  const [empty, setEmpty] = useState(false)
  useEffect(() => {
    satApi
      .skillMap()
      .then(r => setEmpty((r?.skills ?? []).length > 0 && (r?.skills ?? []).every(s => !s.n)))
      .catch(() => setEmpty(false))
  }, [])
  if (!empty) return null
  return (
    <section aria-label="Start here" className="space-y-3 rounded-lg border-2 border-[var(--primary)] bg-[var(--primary)]/5 p-5">
      <h2 className="text-lg font-semibold">New here? Start with ten questions.</h2>
      <p className="max-w-[62ch] text-[15px]">
        Answer a few practice questions and this page fills in with where you are strong, where you slip and why. It takes about ten minutes.
      </p>
      <ol className="m-0 list-decimal space-y-1 pl-5 text-[15px]">
        <li>
          <Link href="/sat/practice?section=finance" className="font-medium underline">
            {`Practice ${cluster} questions`}
          </Link>{' '}
          and read the explanation after each one.
        </li>
        <li>
          When you miss one, tag why (misread, careless, didn&apos;t know it). That is how the app spots your habits.
        </li>
        <li>
          Then try a <Link href="/sat/case" className="font-medium underline">case study</Link> or a <Link href="/sat/mock" className="font-medium underline">timed mock exam</Link>.
        </li>
      </ol>
    </section>
  )
}
