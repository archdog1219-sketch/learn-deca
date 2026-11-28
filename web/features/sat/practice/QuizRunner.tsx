'use client'

import React, { useCallback, useEffect, useRef, useState } from 'react'
import { SatApiError, satApi } from '../api'
import type { QuizResult, QuizStart } from '../types'
import { QuestionCard } from './QuestionCard'

interface Props {
  quizId: string
  onExit: () => void
  /** Called once the result is in, so the roadmap can refresh. */
  onFinished: () => void
}

/** A checkpoint or area test: one question at a time, no feedback until the end, then a result. */
export function QuizRunner({ quizId, onExit, onFinished }: Props) {
  const [quiz, setQuiz] = useState<QuizStart | null>(null)
  const [index, setIndex] = useState(0)
  const [result, setResult] = useState<QuizResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const answers = useRef<{ question_id: string; answer: string; time_seconds?: number }[]>([])

  const start = useCallback(async () => {
    setQuiz(null)
    setResult(null)
    setError(null)
    setIndex(0)
    answers.current = []
    try {
      setQuiz(await satApi.quizStart(quizId))
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    }
  }, [quizId])

  useEffect(() => {
    void start()
  }, [start])

  const record = async (answer: string, seconds: number) => {
    if (!quiz) return
    answers.current.push({ question_id: quiz.questions[index].id, answer, time_seconds: seconds })
    if (index + 1 < quiz.questions.length) return setIndex(index + 1)
    setBusy(true)
    try {
      setResult(await satApi.quizSubmit(quiz.quiz_id, answers.current))
      onFinished()
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (error)
    return (
      <div className="space-y-3">
        <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
          {error}
        </p>
        <button type="button" onClick={onExit} className="rounded-md border px-3 py-2 text-sm">
          Back to practice
        </button>
      </div>
    )
  if (!quiz) return <p className="text-sm">Getting your questions…</p>

  if (result) {
    const byId = new Map(result.results.map(r => [r.question_id, r]))
    return (
      <section aria-label="Quiz result" className="space-y-4">
        <div
          className="space-y-2 rounded-xl p-8 text-center text-white"
          style={{ background: result.passed ? '#1a56c4' : '#7a2e2e' }}
        >
          <h2 className="text-3xl font-bold">{result.passed ? 'You passed!' : 'Not yet'}</h2>
          <p className="text-lg">
            {result.passed ? `${result.correct} of ${result.n} correct` : `${result.correct} of ${result.n} correct — you needed ${result.needed}`}
          </p>
        </div>
        <ul className="space-y-1 text-sm">
          {quiz.questions.map((q, i) => {
            const r = byId.get(q.id)
            return r && !r.correct ? (
              <li key={q.id} className="text-red-600 dark:text-red-400">
                {`Question ${i + 1}: correct answer ${r.correct_answer}`}
              </li>
            ) : null
          })}
        </ul>
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => void start()} className="rounded-md border px-4 py-2 text-sm">
            Try again
          </button>
          <button
            type="button"
            onClick={onExit}
            className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white"
          >
            Back to practice
          </button>
        </div>
      </section>
    )
  }

  const last = index + 1 === quiz.questions.length
  return (
    <section aria-label="Quiz" className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">{quiz.title}</h2>
          <p className="text-sm text-[var(--muted-foreground,#6b7280)]">{`Question ${index + 1} of ${quiz.questions.length}`}</p>
        </div>
        <button type="button" onClick={onExit} className="rounded-md border px-3 py-1.5 text-sm">
          Leave quiz
        </button>
      </div>
      <div
        role="progressbar"
        aria-label="Quiz progress"
        aria-valuemin={0}
        aria-valuemax={quiz.questions.length}
        aria-valuenow={index}
        className="h-2 overflow-hidden rounded-full bg-[var(--muted,#e5e7eb)]"
      >
        <div className="h-full rounded-full bg-[#7c6fd6]" style={{ width: `${(index / quiz.questions.length) * 100}%` }} />
      </div>
      <QuestionCard
        key={quiz.questions[index].id}
        question={quiz.questions[index]}
        disabled={busy}
        submitLabel={last ? 'Finish quiz' : 'Next'}
        onSubmit={(a, s) => void record(a, s)}
      />
    </section>
  )
}
