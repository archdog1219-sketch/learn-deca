'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { satApi } from '@/features/sat/api'

/** Send first-time students to setup and returning ones to their progress. */
export default function SatIndex() {
  const router = useRouter()
  useEffect(() => {
    satApi
      .profile()
      .then(profile => router.replace(profile.onboarded ? '/sat/home' : '/sat/setup'))
      .catch(() => router.replace('/sat/setup'))
  }, [router])
  return null
}
