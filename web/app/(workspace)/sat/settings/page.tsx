'use client'

import { ClusterEditor } from '@/features/sat/settings/ClusterEditor'
import { HelperEditor } from '@/features/sat/settings/HelperEditor'
import { RoutingEditor } from '@/features/sat/settings/RoutingEditor'
import { UsageMeter } from '@/features/sat/settings/UsageMeter'

export default function SatSettingsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Your AI tutor</h1>
      <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
        If you are not sure, leave this as it is. Under Advanced, smaller models answer faster and use less of your plan; the biggest one always asks before it runs.
      </p>
      <ClusterEditor />
      <RoutingEditor />
      <HelperEditor />
      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Usage so far</h2>
        <UsageMeter />
      </section>
    </div>
  )
}
