'use client'

import { Suspense, useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { satApi } from '@/features/sat/api'
import { PracticeSession } from '@/features/sat/practice/PracticeSession'
import { QuizRunner } from '@/features/sat/practice/QuizRunner'
import { Roadmap } from '@/features/sat/practice/Roadmap'
import { StylePicker } from '@/features/sat/practice/StylePicker'
import { TrackSetup } from '@/features/sat/practice/TrackSetup'
import type { MasteryView, PracticeTrack } from '@/features/sat/types'

/** Parse ?section= (a link from the plan page) into a path, or null to show the choices. */
const fromLink = (value: string | null): PracticeTrack | null =>
  value === 'finance' || value === 'core' || value === 'mixed' ? value : null

function PracticeScreen() {
  const [track, setTrack] = useState<PracticeTrack | null>(fromLink(useSearchParams().get('section')))
  const [mastery, setMastery] = useState<MasteryView | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [quizId, setQuizId] = useState<string | null>(null)

  const refresh = useCallback(() => {
    if (!track) return
    satApi.mastery(track).then(setMastery).catch(() => setMastery(null))
  }, [track])
  useEffect(refresh, [refresh])

  const choose = (next: PracticeTrack | null) => {
    setTrack(next)
    setSelected(null)
    setQuizId(null)
    setMastery(null)
    window.history.replaceState(null, '', next && next !== 'mixed' ? `/sat/practice?section=${next}` : '/sat/practice')
  }
  const skip = (id: string) => void satApi.skipDomain(id).then(() => (setSelected(null), refresh()))
  const unskip = (id: string) => void satApi.unskipDomain(id).then(refresh)

  if (!track)
    return (
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-xl font-semibold">What do you want to practice?</h1>
          <StylePicker />
        </div>
        <TrackSetup onStart={choose} />
      </div>
    )

  return (
    <div className="space-y-5">
      {mastery && (
        <Roadmap
          mastery={mastery}
          selected={selected}
          onSelect={id => {
            setSelected(id)
            setQuizId(null)
          }}
          onStartQuiz={setQuizId}
          onSkip={skip}
          onUnskip={unskip}
          onChangeTrack={() => choose(null)}
        />
      )}
      {quizId ? (
        <QuizRunner key={quizId} quizId={quizId} onExit={() => setQuizId(null)} onFinished={refresh} />
      ) : (
        <PracticeSession
          mode="practice"
          track={track}
          domainId={selected ?? mastery?.current ?? null}
          onAnswered={refresh}
        />
      )}
    </div>
  )
}

export default function PracticePage() {
  return (
    <Suspense fallback={null}>
      <PracticeScreen />
    </Suspense>
  )
}
