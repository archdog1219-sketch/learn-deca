'use client'

import React from 'react'
import { bankImageUrl } from '../api'
import { SatMath } from '../SatMath'
import type { AnswerResult } from '../types'

/** The exam's own rationale and the skill it tests, shown free after an answer. */
export function OfficialExplanation({
  questionId,
  result,
  aiMade = false,
}: {
  questionId: string
  result: AnswerResult
  /** The question was written by the tutor, so its explanation is not an official one. */
  aiMade?: boolean
}) {
  if (!result.rationale_text && !result.rationale_image && !result.indicator) return null
  return (
    <section aria-label={aiMade ? "Explanation" : "Official explanation"} className="space-y-2 rounded-md border p-3">
      <h3 className="text-sm font-semibold">{aiMade ? "Why this answer (written by your tutor)" : "Official explanation"}</h3>
      {result.indicator && (
        <p className="text-xs font-medium text-[var(--muted-foreground,#6b7280)]">{`Tests: ${result.indicator}`}</p>
      )}
      {result.rationale_text && (
        <SatMath text={result.rationale_text} className="text-sm leading-relaxed" />
      )}
      {result.rationale_image && (
        // eslint-disable-next-line @next/next/no-img-element
        <img
          src={bankImageUrl(questionId, 'rationale')}
          alt="Official explanation"
          className="max-w-full rounded bg-white"
        />
      )}
    </section>
  )
}
