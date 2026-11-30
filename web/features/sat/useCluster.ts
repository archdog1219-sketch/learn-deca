'use client'

import { useEffect, useState } from 'react'
import { satApi } from './api'

let cached: string | null = null
const listeners = new Set<(name: string) => void>()

/** Tell every screen the student's cluster changed (after they pick another in Settings). */
export function announceCluster(name: string) {
  cached = name
  listeners.forEach(fn => fn(name))
}

/** The DECA career cluster the student is preparing for, for the words on screen. Starts as "Finance" until the saved choice arrives. */
export function useCluster(): string {
  const [name, setName] = useState(cached ?? 'Finance')
  useEffect(() => {
    listeners.add(setName)
    if (cached === null) {
      Promise.resolve(satApi.profile?.())
        .then(p => {
          cached = p?.cluster || 'Finance'
          setName(cached)
        })
        .catch(() => undefined)
    } else {
      setName(cached)
    }
    return () => {
      listeners.delete(setName)
    }
  }, [])
  return name
}
