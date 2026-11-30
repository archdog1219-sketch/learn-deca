'use client'

import React, { useCallback, useEffect, useRef, useState } from 'react'
import { SatApiError, satApi } from '../api'
import { SatMath } from '../SatMath'
import type { Explanation, MockExam as Exam, MockHistoryRow, MockResult, PublicQuestion } from '../types'
import { ExplanationPanel } from '../practice/ExplanationPanel'

type Phase = 'start' | 'running' | 'results'
type MissFilter = 'wrong' | 'skipped' | 'all'

const clock = (seconds: number) => {
  const s = Math.max(0, seconds)
  return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`
}
/** One missed question in the review: every choice, yours and the right one marked, and the tutor on request. */
function MissedCard({ question, yourAnswer, correct }: { question: PublicQuestion | undefined; yourAnswer: string | null; correct: string }) {
  const [explanation, setExplanation] = useState<Explanation | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const explain = async () => {
    if (!question) return
    setBusy(true)
    setError(null)
    try {
      setExplanation(await satApi.explain({ question_id: question.id, answer: yourAnswer ?? 'IDK', deep: false }))
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return (
    <li className="space-y-2 rounded-lg border p-3 text-sm">
      <SatMath text={question?.stem_latex ?? ''} />
      <ul aria-label="Answer choices" className="m-0 list-none space-y-1 p-0">
        {(question?.choices ?? []).map(c => {
          const right = c.label === correct
          const mine = c.label === yourAnswer
          return (
            <li key={c.label} data-state={right ? 'correct' : mine ? 'yours' : 'other'} className={`flex gap-2 rounded px-2 py-1 ${right ? 'bg-green-500/10 font-medium text-green-800 dark:text-green-300' : mine ? 'bg-red-500/10 text-red-700 dark:text-red-300' : ''}`}>
              <b>{c.label}.</b>
              <SatMath text={c.text_latex} className="[&_p]:my-0" />
              {right && <span className="ml-auto shrink-0">Correct answer</span>}
              {mine && !right && <span className="ml-auto shrink-0">Your answer</span>}
            </li>
          )
        })}
      </ul>
      {!yourAnswer && <p className="text-red-700 dark:text-red-300">You didn&apos;t answer this one.</p>}
      {error && (
        <p role="alert" className="text-red-700">
          {error}
        </p>
      )}
      {explanation ? (
        <ExplanationPanel explanation={explanation} />
      ) : (
        <button type="button" disabled={busy || !question} onClick={() => void explain()} className="rounded-md border px-3 py-1.5 text-sm">
          {busy ? 'Explaining…' : 'Explain this one'}
        </button>
      )}
    </li>
  )
}

const spoken = (seconds: number) => `${Math.floor(seconds / 60)} min ${seconds % 60} s`

/** A timed run through the exam: no feedback until the end, flag questions to come back to, submit or run out of time. */
export function MockExam() {
  const [filter, setFilter] = useState<MissFilter | null>(null)
  const [phase, setPhase] = useState<Phase>('start')
  const [history, setHistory] = useState<MockHistoryRow[]>([])
  const [minutes, setMinutes] = useState(90)
  const [exam, setExam] = useState<Exam | null>(null)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [flagged, setFlagged] = useState<Record<string, boolean>>({})
  const [index, setIndex] = useState(0)
  const [confirming, setConfirming] = useState(false)
  const [result, setResult] = useState<MockResult | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [now, setNow] = useState(() => Date.now())
  const startedAt = useRef(0)
  const submitted = useRef(false)
  const top = useRef<HTMLDivElement>(null)
  const confirmBox = useRef<HTMLDivElement>(null)

  const loadHistory = useCallback(() => {
    satApi.mockHistory().then(r => setHistory(r.exams)).catch(() => setHistory([]))
  }, [])
  useEffect(loadHistory, [loadHistory])

  const start = async () => {
    setError(null)
    setBusy(true)
    try {
      const drawn = await satApi.mockStart({ minutes })
      setExam(drawn)
      setAnswers({})
      setFlagged({})
      setIndex(0)
      setConfirming(false)
      submitted.current = false
      startedAt.current = Date.now()
      setNow(Date.now())
      setPhase('running')
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const submit = useCallback(async () => {
    if (!exam || submitted.current) return
    submitted.current = true
    setBusy(true)
    setConfirming(false)
    try {
      const used = Math.round((Date.now() - startedAt.current) / 1000)
      setResult(
        await satApi.mockSubmit(
          exam.questions.map(q => ({ question_id: q.id, answer: answers[q.id] ?? null })),
          used
        )
      )
      setPhase('results')
      loadHistory()
    } catch (e) {
      submitted.current = false
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }, [exam, answers, loadHistory])

  useEffect(() => {
    if (phase !== 'running') return
    const timer = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [phase])

  useEffect(() => {
    if (phase === 'results') top.current?.scrollIntoView?.({ block: 'start' }) // the score banner first, not the bottom of the review
  }, [phase])
  useEffect(() => {
    if (confirming) confirmBox.current?.scrollIntoView?.({ block: 'center', behavior: 'smooth' })
  }, [confirming])

  const total = exam ? exam.minutes * 60 : 0
  const remaining = total - Math.floor((now - startedAt.current) / 1000)
  useEffect(() => {
    if (phase === 'running' && exam && remaining <= 0) void submit()
  }, [phase, exam, remaining, submit])

  if (phase === 'start')
    return (
      <section className="space-y-5">
        <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
          A full run in the exam&apos;s own mix of areas. You see no answers until you submit, like the real thing.
        </p>
        {error && (
          <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
            {error}
          </p>
        )}
        <div className="flex flex-wrap items-end gap-4">
          <label className="space-y-1 text-sm">
            <span className="block font-medium">Time limit (minutes)</span>
            <input
              type="number"
              min={5}
              max={240}
              value={minutes}
              onChange={e => setMinutes(Number(e.target.value))}
              className="w-28 rounded-md border bg-transparent px-3 py-2"
            />
          </label>
          <button
            type="button"
            disabled={busy}
            onClick={() => void start()}
            className="rounded-md bg-[var(--primary,#2563eb)] px-5 py-2 text-sm font-medium text-white disabled:opacity-50"
          >
            Start mock exam
          </button>
        </div>
        {history.length > 0 && (
          <div className="space-y-2">
            <h2 className="text-lg font-semibold">Past mock exams</h2>
            <ul className="space-y-1 text-sm">
              {history.map(h => (
                <li key={h.taken_at}>
                  {`${h.percent}% (${h.correct} of ${h.n}) · ${Math.round(h.seconds / 60)} min · ${new Date(h.taken_at * 1000).toLocaleDateString()}`}
                </li>
              ))}
            </ul>
          </div>
        )}
      </section>
    )

  if (phase === 'results' && result && exam) {
    const byId = new Map(exam.questions.map(q => [q.id, q]))
    const wrongCount = result.misses.filter(m => m.student_answer !== null).length
    // Show the questions you got wrong first; a 100-question exam with most left blank would otherwise be a wall of "skipped".
    const shownFilter = filter ?? (wrongCount > 0 ? 'wrong' : 'all')
    const shownMisses = result.misses.filter(m => (shownFilter === 'all' ? true : shownFilter === 'wrong' ? m.student_answer !== null : m.student_answer === null))
    const areas = [...result.by_area].sort((a, b) => a.correct / a.n - b.correct / b.n || b.n - a.n)
    return (
      <section className="space-y-6">
        <div ref={top} className="space-y-1 rounded-xl bg-[#1a56c4] p-6 text-white">
          <p className="text-sm uppercase tracking-wide opacity-80">Your score</p>
          <p className="text-3xl font-bold">{`${result.correct} of ${result.n} — ${result.percent}%`}</p>
          <p className="text-sm">{`Time used: ${spoken(result.seconds_used)}`}</p>
        </div>
        <div className="space-y-2">
          <h2 className="text-lg font-semibold">By area (weakest first)</h2>
          {areas.map(a => (
            <div key={a.skill_id} data-testid="area-row" className="space-y-1">
              <p className="text-sm">{`${a.name} — ${a.correct} of ${a.n} (${Math.round((100 * a.correct) / a.n)}%)`}</p>
              <div className="h-2 overflow-hidden rounded-full bg-[var(--muted,#e5e7eb)]">
                <div className="h-full rounded-full bg-[#7c6fd6]" style={{ width: `${(100 * a.correct) / a.n}%` }} />
              </div>
            </div>
          ))}
        </div>
        {result.misses.length > 0 && (
          <div className="space-y-2">
            <h2 className="text-lg font-semibold">Questions to review</h2>
            <div role="group" aria-label="Show" className="flex flex-wrap gap-2 text-sm">
              {([
                ['wrong', `Wrong answers (${wrongCount})`],
                ['skipped', `Skipped (${result.misses.length - wrongCount})`],
                ['all', `All (${result.misses.length})`],
              ] as const).map(([id, label]) => (
                <button key={id} type="button" aria-pressed={shownFilter === id} onClick={() => setFilter(id)} className={`rounded-full border px-3 py-1 ${shownFilter === id ? 'border-[var(--primary,#2563eb)] bg-[var(--primary,#2563eb)]/10 font-medium' : ''}`}>
                  {label}
                </button>
              ))}
            </div>
            <ul aria-label="Missed questions" className="space-y-3">
              {shownMisses.map(m => (
                <MissedCard key={m.question_id} question={byId.get(m.question_id)} yourAnswer={m.student_answer} correct={m.correct_answer} />
              ))}
            </ul>
            <p className="text-xs text-[var(--muted-foreground,#6b7280)]">
              Tap Explain on any question for the tutor&apos;s walk-through, or practice the weakest areas first.
            </p>
          </div>
        )}
        <button
          type="button"
          onClick={() => {
            setPhase('start')
            setResult(null)
          }}
          className="rounded-md border px-4 py-2 text-sm"
        >
          Take another mock exam
        </button>
      </section>
    )
  }

  if (!exam) return null
  const current = exam.questions[index]
  const answered = exam.questions.filter(q => answers[q.id]).length
  const blank = exam.questions.length - answered
  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm font-medium">{`Answered ${answered} of ${exam.questions.length}`}</p>
        <p role="timer" aria-label="Time left" className={`font-mono text-xl font-semibold ${remaining < 300 ? 'text-red-600' : ''}`}>
          {clock(remaining)}
        </p>
      </div>
      {error && (
        <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3 text-sm">
          {error}
        </p>
      )}
      {confirming && (
        <div ref={confirmBox} role="dialog" aria-label="Submit the exam" className="space-y-3 rounded-xl border-2 border-amber-500 bg-amber-500/5 p-4">
          <p className="text-sm">
            {blank > 0
              ? `${blank} ${blank === 1 ? 'question is' : 'questions are'} unanswered. Unanswered questions count as wrong.`
              : 'Submit your exam?'}
          </p>
          <div className="flex gap-2">
            <button type="button" disabled={busy} onClick={() => void submit()} className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white">
              Submit
            </button>
            <button type="button" onClick={() => setConfirming(false)} className="rounded-md border px-4 py-2 text-sm">
              Keep working
            </button>
          </div>
        </div>
      )}
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="Questions">
        {exam.questions.map((q, i) => {
          const state = [i === index && 'current', answers[q.id] && 'answered', flagged[q.id] && 'flagged'].filter(Boolean).join(' ')
          return (
            <button
              key={q.id}
              type="button"
              aria-label={`Question ${i + 1}`}
              data-state={state}
              onClick={() => setIndex(i)}
              className={`h-8 w-8 rounded border text-xs ${
                i === index ? 'border-[var(--primary,#2563eb)] ring-2 ring-[var(--primary,#2563eb)]/30 ' : ''
              }${answers[q.id] ? 'bg-[#7c6fd6] text-white ' : ''}${flagged[q.id] ? 'outline outline-2 outline-amber-500 ' : ''}`}
            >
              {i + 1}
            </button>
          )
        })}
      </div>

      <div className="space-y-4 rounded-xl border p-5 shadow-sm">
        <div className="flex items-center justify-between">
          <p className="text-sm text-[var(--muted-foreground,#6b7280)]">{`Question ${index + 1} of ${exam.questions.length}`}</p>
          <button
            type="button"
            aria-pressed={Boolean(flagged[current.id])}
            onClick={() => setFlagged(f => ({ ...f, [current.id]: !f[current.id] }))}
            className="rounded-md border px-3 py-1 text-sm"
          >
            Flag for review
          </button>
        </div>
        <SatMath text={current.stem_latex} className="text-base leading-relaxed" />
        <fieldset className="space-y-2">
          <legend className="sr-only">Answer choices</legend>
          {(current.choices ?? []).map(c => {
            const picked = answers[current.id] === c.label
            return (
              <label
                key={c.label}
                className={`flex cursor-pointer items-center gap-3 rounded-lg border-2 p-3 ${
                  picked ? 'border-[var(--primary,#2563eb)] bg-[var(--primary,#2563eb)]/5' : 'border-[var(--border,#d1d5db)]'
                }`}
              >
                <input
                  type="radio"
                  name={`mock-${current.id}`}
                  checked={picked}
                  onChange={() => setAnswers(a => ({ ...a, [current.id]: c.label }))}
                  className="sr-only"
                />
                <span aria-hidden="true" className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 text-sm font-semibold ${picked ? 'border-[var(--primary,#2563eb)] bg-[var(--primary,#2563eb)] text-white' : 'border-current'}`}>
                  {c.label}
                </span>
                <SatMath text={c.text_latex} className="[&_p]:my-0" />
              </label>
            )
          })}
        </fieldset>
        <div className="flex flex-wrap gap-2">
          <button type="button" disabled={index === 0} onClick={() => setIndex(index - 1)} className="rounded-md border px-4 py-2 text-sm disabled:opacity-50">
            Previous
          </button>
          <button type="button" disabled={index === exam.questions.length - 1} onClick={() => setIndex(index + 1)} className="rounded-md border px-4 py-2 text-sm disabled:opacity-50">
            Next
          </button>
          <button type="button" disabled={busy} onClick={() => setConfirming(true)} className="ml-auto rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white">
            Submit exam
          </button>
        </div>
      </div>

    </section>
  )
}
