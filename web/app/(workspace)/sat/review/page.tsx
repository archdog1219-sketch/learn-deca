'use client'

import { PracticeSession } from '@/features/sat/practice/PracticeSession'

export default function ReviewPage() {
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Review your misses</h1>
      <p className="max-w-[64ch] text-sm text-[var(--muted-foreground,#6b7280)]">
        Every question you missed in practice, quizzes or a mock exam comes back here, the one you have waited longest on first. Get it right and it leaves the list; miss it again and it returns.
      </p>
      <PracticeSession mode="practice" review />
    </div>
  )
}
