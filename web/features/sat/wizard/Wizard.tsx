'use client'

import { Loading } from '../Loading'
import React, { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { satApi } from '../api'
import { BankUploader } from '../bank/BankUploader'
import type { AuthMode, SatProfile } from '../types'
import { ConnectClaude } from './ConnectClaude'

type Step = 'connect' | 'bank'

export function Wizard() {
  const router = useRouter()
  const [step, setStep] = useState<Step>('connect')
  const [profile, setProfile] = useState<SatProfile | null>(null)
  const [authMode, setAuthMode] = useState<AuthMode>('claude_code')

  const applyProfile = (p: SatProfile) => {
    setProfile(p)
    setAuthMode(p.auth_mode)
  }

  useEffect(() => {
    let live = true
    satApi.profile().then(p => {
      if (live) applyProfile(p)
    })
    return () => {
      live = false
    }
  }, [])

  if (!profile) return <Loading label="Opening your study space…" />

  const finish = async () => {
    await satApi.updateProfile({ onboarded: true })
    router.push('/sat/practice')
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-semibold">Set up your DECA tutor</h1>
      {step === 'connect' && (
        <ConnectClaude
          profile={profile}
          authMode={authMode}
          onAuthMode={setAuthMode}
          onRecheck={() => void satApi.profile().then(applyProfile)}
          onContinue={async () => {
            if (authMode !== profile.auth_mode) await satApi.updateProfile({ auth_mode: authMode })
            setStep('bank')
          }}
        />
      )}
      {step === 'bank' && (
        <section className="space-y-4">
          <h2 className="text-lg font-semibold">Add your sample exam</h2>
          <p className="text-sm text-[var(--muted-foreground,#6b7280)]">
            Choose the DECA Finance cluster sample exam PDF (the one that includes its answer key). It is read on
            your computer, so it costs no Claude usage. You can add more exams later in the Question bank.
          </p>
          <BankUploader />
          <button
            type="button"
            onClick={() => void finish()}
            className="rounded-md bg-[var(--primary,#2563eb)] px-4 py-2 text-sm font-medium text-white"
          >
            Start studying
          </button>
        </section>
      )}
    </div>
  )
}
