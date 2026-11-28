'use client'

import { CaseCoach } from '@/features/sat/case/CaseCoach'

export default function CasePage() {
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Case study practice</h1>
      <CaseCoach />
    </div>
  )
}
