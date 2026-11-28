'use client'

import { RoutingEditor } from '@/features/sat/settings/RoutingEditor'
import { UsageMeter } from '@/features/sat/settings/UsageMeter'

export default function SatSettingsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Models and usage</h1>
      <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
        Haiku is fastest and lightest, Sonnet is balanced, Opus is the most capable. Opus tasks always ask before running.
      </p>
      <RoutingEditor />
      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Usage so far</h2>
        <UsageMeter />
      </section>
    </div>
  )
}
