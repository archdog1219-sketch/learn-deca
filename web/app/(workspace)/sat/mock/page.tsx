'use client'

import { MockExam } from '@/features/sat/mock/MockExam'

export default function MockExamPage() {
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Mock exam</h1>
      <MockExam />
    </div>
  )
}
