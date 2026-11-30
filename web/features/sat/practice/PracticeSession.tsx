'use client'

import React, { useCallback, useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { SatApiError, satApi } from '../api'
import type { AnswerResult, Explanation, PracticeTrack, PublicQuestion } from '../types'
import { OpusConfirm } from '../OpusConfirm'
import { ExplanationChat } from './ExplanationChat'
import { ExplanationPanel } from './ExplanationPanel'
import { MistakeReason } from './MistakeReason'
import { OfficialExplanation } from './OfficialExplanation'
import { QuestionCard } from './QuestionCard'

/** What is sent as the answer when the student taps "I don't know" (the server tells the tutor in words). */
const DONT_KNOW = 'IDK'

interface Props {
  mode: 'practice' | 'diagnostic'
  skillIds?: string[]
  /** An area chosen by hand; otherwise the server picks the weakest open one. */
  domainId?: string | null
  /** Which path the roadmap is on; the server works on that path's current skill. */
  track?: PracticeTrack
  /** Serve questions the student has missed (longest waiting first) instead of new ones. */
  review?: boolean
  /** Called after each saved answer so the mastery bar can refresh. */
  onAnswered?: () => void
  onFinish?: () => void
}

export function PracticeSession({ mode, skillIds, domainId, track, review, onAnswered, onFinish }: Props) {
  const [question, setQuestion] = useState<PublicQuestion | null>(null)
  const [queue, setQueue] = useState<PublicQuestion[]>([])
  const [index, setIndex] = useState(0)
  const [answer, setAnswer] = useState<string | null>(null)
  const [result, setResult] = useState<AnswerResult | null>(null)
  const [explanation, setExplanation] = useState<Explanation | null>(null)
  const [busy, setBusy] = useState(false)
  const [confirmOpus, setConfirmOpus] = useState(false)
  const [error, setError] = useState<SatApiError | Error | null>(null)
  const seen = useRef<string[]>([])
  const resultRef = useRef<HTMLDivElement>(null)

  const reset = () => {
    setAnswer(null)
    setResult(null)
    setExplanation(null)
    setError(null)
  }

  // The roadmap above can push the result off screen, so bring it into view as soon as an answer is graded.
  useEffect(() => {
    if (result) resultRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'start' })
  }, [result])

  const loadNext = useCallback(async () => {
    reset()
    try {
      const next = review ? await satApi.reviewNext(seen.current) : await satApi.next({ skill_ids: skillIds, exclude: seen.current, ...(domainId ? { domain_id: domainId } : {}), ...(track ? { track } : {}) })
      seen.current.push(next.id)
      setQuestion(next)
    } catch (e) {
      setQuestion(null)
      setError(e as Error)
    }
  }, [skillIds, domainId, track, review])

  useEffect(() => {
    if (mode === 'practice') {
      void loadNext()
      return
    }
    satApi
      .diagnostic()
      .then(({ questions }) => {
        setQueue(questions)
        setQuestion(questions[0] ?? null)
        if (!questions.length)
          setError(new SatApiError('bank_empty', 'No diagnostic questions yet.', 404))
      })
      .catch(e => setError(e as Error))
  }, [mode, loadNext])

  const submit = async (value: string, seconds: number) => {
    if (!question) return
    setBusy(true)
    setError(null)
    try {
      setResult(
        await satApi.answer({ question_id: question.id, answer: value, time_seconds: seconds })
      )
      setAnswer(value)
      onAnswered?.()
      if (value === DONT_KNOW) void explain(false, value) // they asked to be shown: explain without another click
    } catch (e) {
      setError(e as Error)
    } finally {
      setBusy(false)
    }
  }

  const explain = async (deep: boolean, given: string | null = answer) => {
    if (!question || given === null) return
    setBusy(true)
    setError(null)
    try {
      const body = deep
        ? { question_id: question.id, answer: given, deep: true, confirmed: true }
        : { question_id: question.id, answer: given, deep: false }
      setExplanation(await satApi.explain(body))
    } catch (e) {
      setError(e as Error)
    } finally {
      setBusy(false)
    }
  }

  const advance = () => {
    if (mode === 'practice') return void loadNext()
    const next = index + 1
    if (next >= queue.length) return onFinish?.()
    reset()
    setIndex(next)
    setQuestion(queue[next])
  }

  const lastDiagnostic = mode === 'diagnostic' && index + 1 >= queue.length

  const main = (
    <div className="space-y-4">
      {mode === 'diagnostic' && queue.length > 0 && (
        <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
          Question {index + 1} of {queue.length}
        </p>
      )}
      {error && (
        <div role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
          {error instanceof SatApiError ? error.hint : error.message}
          {error instanceof SatApiError && error.code === 'nothing_to_review' && (
            <>
              {' '}
              <Link href="/sat/practice" className="underline">
                Back to practice
              </Link>
            </>
          )}
          {error instanceof SatApiError && error.code === 'bank_empty' && (
            <>
              {' '}
              <Link href="/sat/bank" className="underline">
                Open the question bank
              </Link>
            </>
          )}
        </div>
      )}
      {question && (
        <div className="rounded-xl border bg-[var(--card,transparent)] p-5 shadow-sm">
        <QuestionCard
          key={question.id}
          question={question}
          disabled={busy || result !== null}
          onSubmit={submit}
          onDontKnow={seconds => void submit(DONT_KNOW, seconds)}
        />
        </div>
      )}
      {result && (
        <div
          ref={resultRef}
          className={`scroll-mt-4 space-y-3 rounded-xl border-l-4 p-4 ${
            result.correct ? 'border-green-500 bg-green-500/5' : 'border-red-500 bg-red-500/5'
          }`}
        >
          <p
            className={`text-lg font-semibold ${result.correct ? 'text-green-600 dark:text-green-400' : 'text-red-600 dark:text-red-400'}`}
          >
            {result.correct ? 'Correct' : answer === DONT_KNOW ? "Let's learn this one" : 'Wrong'}
          </p>
          <p>Correct answer: {result.correct_answer}</p>
          {!result.correct && result.attempt_id && mode === 'practice' && (
            <MistakeReason attemptId={result.attempt_id} />
          )}
          {question && <OfficialExplanation questionId={question.id} result={result} aiMade={question.generated} />}
          {question?.generated && (
            <button
              type="button"
              onClick={() => {
                void satApi.removeQuestion(question.id).catch(() => undefined)
                void loadNext()
              }}
              className="text-sm underline"
            >
              This AI-made question looks wrong: remove it
            </button>
          )}
          {explanation ? (
            <>
              <ExplanationPanel explanation={explanation} />
              {question && answer !== null && (
                <ExplanationChat
                  key={question.id}
                  questionId={question.id}
                  answer={answer}
                  explanation={explanation.text}
                />
              )}
            </>
          ) : (
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() => void explain(false)}
                className="rounded-md border px-3 py-2 text-sm"
              >
                Explain
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => setConfirmOpus(true)}
                className="rounded-md border px-3 py-2 text-sm"
              >
                Explain deeper
              </button>
            </div>
          )}
          <button
            type="button"
            onClick={advance}
            className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white"
          >
            {lastDiagnostic ? 'Finish' : 'Next question'}
          </button>
        </div>
      )}
      {confirmOpus && (
        <OpusConfirm
          title="Use Claude Opus for a deeper explanation?"
          onCancel={() => setConfirmOpus(false)}
          onConfirm={() => {
            setConfirmOpus(false)
            void explain(true)
          }}
        />
      )}
    </div>
  )

  return main
}
