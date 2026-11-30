import type { ReactNode } from 'react'
import Link from 'next/link'
import { ReviewLink } from '@/features/sat/ReviewLink'
import { PlanBanner } from '@/features/sat/PlanBanner'
import { UsageMeter } from '@/features/sat/settings/UsageMeter'

export default function SatLayout({ children }: { children: ReactNode }) {
  return (
    <div className="h-full overflow-y-auto [scrollbar-gutter:stable]">
      <div className="mx-auto w-full max-w-5xl px-4 py-6">
        <header className="mb-6 flex flex-wrap items-center justify-between gap-4">
          <nav aria-label="DECA sections" className="flex flex-wrap gap-x-5 gap-y-2 text-sm font-semibold [&_a]:border-b-2 [&_a]:border-transparent [&_a]:pb-1 [&_a:hover]:border-[#f2a900]">
            <Link href="/sat/home">Progress</Link>
            <Link href="/sat/practice">Practice</Link>
            <ReviewLink />
            <Link href="/sat/mock">Mock exam</Link>
            <Link href="/sat/case">Case study</Link>
            <Link href="/sat/bank">Question bank</Link>
            <Link href="/sat/settings">Your AI</Link>
          </nav>
          <UsageMeter compact />
        </header>
        <PlanBanner />
        {children}
      </div>
    </div>
  )
}
