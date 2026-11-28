'use client'

import React, { useState } from 'react'
import { SatApiError, satApi } from '../api'
import type { CaseReview, CaseStudy } from '../types'

const message = (e: unknown) => (e instanceof SatApiError ? e.hint : (e as Error).message)

/** Practice for the team decision making case: read a scenario, write your recommendation, get judge-style feedback. */
export function CaseCoach() {
  const [study, setStudy] = useState<CaseStudy | null>(null)
  const [theme, setTheme] = useState('')
  const [plan, setPlan] = useState('')
  const [review, setReview] = useState<CaseReview | null>(null)
  const [showIssues, setShowIssues] = useState(false)
  const [busy, setBusy] = useState<'case' | 'review' | null>(null)
  const [error, setError] = useState<string | null>(null)

  const fetchCase = async () => {
    setBusy('case')
    setError(null)
    try {
      const next = await satApi.caseNew(theme.trim() || undefined)
      setStudy(next)
      setPlan('')
      setReview(null)
      setShowIssues(false)
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(null)
    }
  }

  const getFeedback = async () => {
    if (!study || !plan.trim()) return
    setBusy('review')
    setError(null)
    try {
      setReview(await satApi.caseReview(study, plan))
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="space-y-6">
      {error && (
        <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
          {error}
        </p>
      )}

      {!study ? (
        <section className="space-y-4">
          <p className="max-w-prose text-sm text-[var(--muted-foreground,#6b7280)]">
            In the team event you get a business scenario, a short preparation time, then present a recommendation.
            Practice here: read a case, write what you would say, and get feedback like a judge&apos;s.
          </p>
          <label className="block space-y-1 text-sm">
            <span className="font-medium">Theme (optional)</span>
            <input
              value={theme}
              onChange={e => setTheme(e.target.value)}
              placeholder="e.g. insurance, a credit union, retirement planning"
              className="w-full max-w-md rounded-md border bg-transparent px-3 py-2"
            />
          </label>
          <button
            type="button"
            disabled={busy !== null}
            onClick={() => void fetchCase()}
            className="rounded-md bg-[var(--primary,#2563eb)] px-5 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            {busy === 'case' ? 'Writing your case…' : 'Get a case'}
          </button>
        </section>
      ) : (
        <>
          <section className="space-y-3 rounded-xl border p-5 shadow-sm">
            <h2 className="text-xl font-semibold">{study.title}</h2>
            <p className="max-w-prose leading-relaxed">{study.scenario}</p>
            <div>
              <h3 className="text-sm font-semibold">What you need to recommend</h3>
              <ul className="list-disc pl-5 text-sm">
                {study.tasks.map(t => (
                  <li key={t}>{t}</li>
                ))}
              </ul>
            </div>
            {showIssues ? (
              <div>
                <h3 className="text-sm font-semibold">What a strong team would spot</h3>
                <ul className="list-disc pl-5 text-sm">
                  {study.issues.map(i => (
                    <li key={i}>{i}</li>
                  ))}
                </ul>
              </div>
            ) : (
              <button type="button" onClick={() => setShowIssues(true)} className="text-sm underline">
                Show what a strong team would spot
              </button>
            )}
          </section>

          <section className="space-y-3">
            <label className="block space-y-1 text-sm">
              <span className="font-medium">Your recommendation</span>
              <textarea
                value={plan}
                rows={10}
                maxLength={9000}
                onChange={e => setPlan(e.target.value)}
                placeholder="Write it like you would say it: the problem, your options, your recommendation, the risk."
                className="w-full max-w-prose rounded-md border bg-transparent px-3 py-2 leading-relaxed"
              />
            </label>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy !== null || !plan.trim()}
                onClick={() => void getFeedback()}
                className="rounded-md bg-[var(--primary,#2563eb)] px-5 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                {busy === 'review' ? 'Reading your plan…' : 'Get feedback'}
              </button>
              <button type="button" disabled={busy !== null} onClick={() => void fetchCase()} className="rounded-md border px-4 py-2 text-sm">
                New case
              </button>
            </div>
          </section>

          {review && (
            <section aria-label="Feedback" className="space-y-4 rounded-xl border p-5 shadow-sm">
              <h2 className="text-lg font-semibold">Feedback</h2>
              <ul className="space-y-3">
                {review.scores.map(s => (
                  <li key={s.criterion} className="space-y-1">
                    <div className="flex items-baseline justify-between gap-3">
                      <span className="font-medium">{s.criterion}</span>
                      <span className="font-semibold">{`${s.score} / 5`}</span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-[var(--muted,#e5e7eb)]">
                      <div className="h-full rounded-full bg-[#7c6fd6]" style={{ width: `${s.score * 20}%` }} />
                    </div>
                    <p className="text-sm">{s.comment}</p>
                  </li>
                ))}
              </ul>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <h3 className="text-sm font-semibold text-green-700 dark:text-green-400">What worked</h3>
                  <ul className="list-disc pl-5 text-sm">
                    {review.strengths.map(s => (
                      <li key={s}>{s}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3 className="text-sm font-semibold text-amber-700 dark:text-amber-400">To improve</h3>
                  <ul className="list-disc pl-5 text-sm">
                    {review.improvements.map(s => (
                      <li key={s}>{s}</li>
                    ))}
                  </ul>
                </div>
              </div>
              {review.outline && (
                <div>
                  <h3 className="text-sm font-semibold">How a strong response is organized</h3>
                  <p className="text-sm">{review.outline}</p>
                </div>
              )}
              <p className="text-xs text-[var(--muted-foreground,#6b7280)]">
                These criteria are our own reconstruction of what judges look for, not DECA&apos;s official rubric.
              </p>
            </section>
          )}
        </>
      )}
    </div>
  )
}
