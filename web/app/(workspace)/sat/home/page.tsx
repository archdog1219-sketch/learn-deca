'use client'

import Link from 'next/link'
import { StartHere } from '@/features/sat/home/StartHere'
import { useCluster } from '@/features/sat/useCluster'
import { MistakePanel } from '@/features/sat/home/MistakePanel'
import { SkillMapView } from '@/features/sat/home/SkillMapView'

export default function SatHomePage() {
  const cluster = useCluster()
  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-semibold">Your progress</h1>
        <div className="flex flex-wrap gap-2">
          {[
            ['finance', `Study ${cluster}`],
            ['core', 'Study foundations'],
            ['mixed', 'Study everything'],
          ].map(([section, label]) => (
            <Link
              key={section}
              href={section === 'mixed' ? '/sat/practice' : `/sat/practice?section=${section}`}
              className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white"
            >
              {label}
            </Link>
          ))}
        </div>
      </div>
      <StartHere />
      <MistakePanel />
      <section className="space-y-3">
        <h2 className="text-lg font-semibold">Skills</h2>
        <SkillMapView />
      </section>
    </div>
  )
}
