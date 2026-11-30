'use client'

import { useState } from 'react'
import { BankUploader } from '@/features/sat/bank/BankUploader'
import { AreaNamer } from '@/features/sat/bank/AreaNamer'
import { BankBrowser } from '@/features/sat/bank/BankBrowser'
import { BankGenerator } from '@/features/sat/bank/BankGenerator'

export default function BankPage() {
  const [refresh, setRefresh] = useState(0)
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Question bank</h1>
      <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
        Add a DECA sample exam PDF for any cluster (with its answer key). It is read on your computer, with no AI usage, and each question is filed by exam area. Areas the app has not seen before are created for you. Other PDFs of business questions are read by Claude after you confirm.
      </p>
      <BankGenerator onAdded={() => setRefresh(n => n + 1)} />
      <AreaNamer refreshKey={refresh} />
      <BankBrowser refreshKey={refresh} />
      <BankUploader refreshKey={refresh} />
    </div>
  )
}
