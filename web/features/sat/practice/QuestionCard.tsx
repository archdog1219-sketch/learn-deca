'use client'

import React, { useRef, useState, type ReactNode } from 'react'
import { bankImageUrl, bankPartUrl } from '../api'
import { SatMath } from '../SatMath'
import { useHighlighter } from '../tools/useHighlighter'
import type { PublicQuestion } from '../types'

interface Props {
  question: PublicQuestion
  /** Receives the answer and whole seconds spent. The answer key never reaches this component. */
  onSubmit: (answer: string, seconds: number) => void
  disabled?: boolean
  /** Extra toolbar buttons owned by the screen (calculator, reference sheet). */
  toolbarExtra?: ReactNode
  /** Text of the submit button (a quiz says Next / Finish quiz). */
  submitLabel?: string
  /** Shows an "I don't know" button next to Submit; receives the seconds spent. */
  onDontKnow?: (seconds: number) => void
}

const toolButton = (on: boolean) =>
  `rounded-md border px-3 py-1.5 text-sm ${on ? 'border-[var(--primary,#2563eb)] bg-[var(--primary,#2563eb)]/10 font-medium' : ''}`

export function QuestionCard({ question, onSubmit, disabled = false, toolbarExtra, submitLabel = 'Submit', onDontKnow }: Props) {
  const [answer, setAnswer] = useState('')
  const [startedAt] = useState(() => Date.now())
  const [highlightOn, setHighlightOn] = useState(false)
  const [eliminateOn, setEliminateOn] = useState(false)
  const [eliminated, setEliminated] = useState<string[]>([])
  const body = useRef<HTMLDivElement>(null)
  const { clear, supported } = useHighlighter(highlightOn, body)

  const submit = () => {
    const trimmed = answer.trim()
    if (!trimmed || disabled) return
    onSubmit(trimmed, Math.round((Date.now() - startedAt) / 1000))
  }
  const toggleEliminated = (label: string) =>
    setEliminated(prev => (prev.includes(label) ? prev.filter(l => l !== label) : [...prev, label]))

  const isImage = Boolean(question.image)
  const rowsFromPicture = isImage && Boolean(question.choice_images)
  const passage = question.passage_latex?.trim()
  const stem = <SatMath text={question.stem_latex} className="text-base leading-relaxed" />

  // One row per answer: the whole row is the click target, and a crossed-out answer is struck through end to end.
  const choices = (
    <fieldset
      className={isImage && !rowsFromPicture ? 'grid grid-cols-2 gap-2 sm:grid-cols-4' : 'space-y-2'}
      disabled={disabled}
    >
      <legend className="sr-only">Answer choices</legend>
      {(question.choices ?? []).map(choice => {
        const out = eliminated.includes(choice.label)
        const picked = answer === choice.label
        const part = choice.label as 'A' | 'B' | 'C' | 'D'
        return (
          <div key={choice.label} className="flex items-stretch gap-2">
            <label
              data-testid={`row-${choice.label}`}
              data-eliminated={out ? 'true' : 'false'}
              className={`relative flex flex-1 cursor-pointer items-center gap-3 rounded-lg border-2 p-3 ${
                picked
                  ? 'border-[var(--primary,#2563eb)] bg-[var(--primary,#2563eb)]/5'
                  : 'border-[var(--border,#d1d5db)] hover:border-[var(--primary,#2563eb)]/50'
              } ${rowsFromPicture ? (out ? 'bg-neutral-100 text-neutral-900' : 'bg-white text-neutral-900') : out ? 'bg-[var(--muted,#f3f4f6)]' : ''} ${out ? 'opacity-60' : ''}`}
            >
              <input
                type="radio"
                name={`answer-${question.id}`}
                value={choice.label}
                checked={picked}
                onChange={() => setAnswer(choice.label)}
                className="sr-only"
              />
              <span
                aria-hidden="true"
                className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 text-sm font-semibold ${
                  picked
                    ? 'border-[var(--primary,#2563eb)] bg-[var(--primary,#2563eb)] text-white'
                    : 'border-current'
                }`}
              >
                {choice.label}
              </span>
              {rowsFromPicture ? (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={bankPartUrl(question.id, part)}
                  alt={`Choice ${choice.label}`}
                  className="max-w-full"
                />
              ) : (
                choice.text_latex && <SatMath text={choice.text_latex} className="[&_p]:my-0" />
              )}
              {out && (
                <span
                  data-testid={`strike-${choice.label}`}
                  aria-hidden="true"
                  className="pointer-events-none absolute inset-x-2 top-1/2 h-0.5 -translate-y-1/2 bg-current"
                />
              )}
            </label>
            {eliminateOn && (
              <button
                type="button"
                aria-label={`${out ? 'Restore' : 'Eliminate'} choice ${choice.label}`}
                onClick={() => toggleEliminated(choice.label)}
                className="w-10 rounded-lg border text-sm"
              >
                {out ? '↺' : '✕'}
              </button>
            )}
          </div>
        )
      })}
    </fieldset>
  )

  const gridIn = (
    <label className="block space-y-1">
      <span className="text-sm font-medium">Your answer</span>
      <input
        type="text"
        inputMode="decimal"
        value={answer}
        disabled={disabled}
        onChange={event => setAnswer(event.target.value)}
        className="w-40 rounded-md border border-[var(--border,#d1d5db)] bg-transparent px-3 py-2"
        placeholder="e.g. 3/4 or 0.75"
      />
    </label>
  )
  const answerArea = question.kind === 'mcq' ? choices : gridIn

  return (
    <form
      className="space-y-4"
      onSubmit={event => {
        event.preventDefault()
        submit()
      }}
    >
      <style>{`::highlight(sat-user-highlight){background:#fde047;color:#111}`}</style>
      {(question.domain_name || question.difficulty || question.generated) && (
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm font-medium text-[var(--muted-foreground,#6b7280)]">
            {question.domain_name ? `${question.domain_name} · ${question.skill_name ?? ''}` : ''}
          </p>
          {question.generated && (
            <span title="Written by your tutor in the style of the exam, not taken from an official DECA exam" className="rounded-full bg-[var(--primary)]/10 px-2.5 py-0.5 text-xs font-semibold text-[var(--primary)]">
              AI-made
            </span>
          )}
          {question.difficulty && (
            <span
              className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                question.difficulty === 'hard'
                  ? 'bg-red-500/15 text-red-700 dark:text-red-300'
                  : question.difficulty === 'medium'
                    ? 'bg-amber-500/15 text-amber-700 dark:text-amber-300'
                    : 'bg-green-500/15 text-green-700 dark:text-green-300'
              }`}
            >
              {question.difficulty[0].toUpperCase() + question.difficulty.slice(1)}
            </span>
          )}
        </div>
      )}
      <div
        className="flex flex-wrap items-center gap-2 border-b pb-3"
        role="toolbar"
        aria-label="Test tools"
      >
        {supported && !isImage && (
          <button
            type="button"
            aria-pressed={highlightOn}
            onClick={() => setHighlightOn(v => !v)}
            className={toolButton(highlightOn)}
          >
            Highlight
          </button>
        )}
        {highlightOn && supported && !isImage && (
          <button type="button" onClick={clear} className="text-xs underline">
            Clear highlights
          </button>
        )}
        {question.kind === 'mcq' && (
          <button
            type="button"
            aria-pressed={eliminateOn}
            onClick={() => setEliminateOn(v => !v)}
            className={toolButton(eliminateOn)}
          >
            Eliminate answers
          </button>
        )}
        {toolbarExtra}
      </div>

      {isImage ? (
        <div ref={body} className="space-y-4">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={rowsFromPicture ? bankPartUrl(question.id, 'stem') : bankImageUrl(question.id, 'question')}
            alt="Question"
            className="max-w-full rounded-md border bg-white"
          />
          <div className={rowsFromPicture ? 'max-w-3xl' : 'max-w-xl'}>{answerArea}</div>
        </div>
      ) : (
        <div ref={body} className="grid gap-6 md:grid-cols-2 md:divide-x md:[&>*:last-child]:pl-6">
          <div className="space-y-3">
            {passage ? <SatMath text={passage} className="text-base leading-relaxed" /> : stem}
          </div>
          <div className="space-y-4">
            {passage && stem}
            {answerArea}
          </div>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={disabled || !answer.trim()}
          className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {submitLabel}
        </button>
        {onDontKnow && (
          <button
            type="button"
            disabled={disabled}
            onClick={() => onDontKnow(Math.round((Date.now() - startedAt) / 1000))}
            className="rounded-md border px-4 py-2 text-sm disabled:opacity-50"
          >
            I don&apos;t know
          </button>
        )}
      </div>
    </form>
  )
}
