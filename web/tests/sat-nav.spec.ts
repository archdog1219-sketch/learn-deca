import { describe, expect, it } from 'vitest'

import { PRIMARY_NAV, SECONDARY_NAV } from '@/components/sidebar/nav-entries'

describe('SAT Tutor navigation', () => {
  it('shows the SAT study surfaces and the tutor chat in the primary sidebar', () => {
    expect(PRIMARY_NAV.map(entry => entry.href)).toEqual([
      '/sat/home',
      '/sat/practice',
      '/sat/bank',
      '/chat',
    ])
  })

  it('keeps settings reachable', () => {
    expect(SECONDARY_NAV.map(entry => entry.href)).toEqual(['/settings'])
  })

  it('hides the removed study surfaces', () => {
    const hrefs = PRIMARY_NAV.map(entry => entry.href)
    for (const removed of ['/partners', '/calendar', '/kanban', '/co-writer', '/agents', '/space']) {
      expect(hrefs).not.toContain(removed)
    }
  })
})
