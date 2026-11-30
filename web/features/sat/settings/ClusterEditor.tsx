'use client'

import React, { useEffect, useState } from 'react'
import { SatApiError, satApi } from '../api'
import { announceCluster } from '../useCluster'

const OTHER = '__other__'

/** Which DECA career cluster you are preparing for. It changes the wording and what the tutor focuses on; the questions you import decide the exam areas. */
export function ClusterEditor() {
  const [clusters, setClusters] = useState<string[]>([])
  const [choice, setChoice] = useState('Finance')
  const [custom, setCustom] = useState('')
  const [saved, setSaved] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    Promise.resolve(satApi.profile())
      .then(p => {
        const list = p.clusters ?? []
        setClusters(list)
        const current = p.cluster ?? 'Finance'
        if (list.includes(current)) setChoice(current)
        else {
          setChoice(OTHER)
          setCustom(current)
        }
      })
      .catch(() => undefined)
  }, [])

  const save = async () => {
    setError(null)
    setSaved(null)
    const name = choice === OTHER ? custom.trim() : choice
    if (!name) return
    try {
      const p = await satApi.updateProfile({ cluster: name })
      announceCluster(p.cluster ?? name)
      setSaved(`Saved. Learn DECA is now set up for ${p.cluster ?? name}.`)
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    }
  }

  return (
    <section aria-label="Your DECA cluster" className="space-y-3 rounded-lg border p-4 text-sm">
      <h2 className="text-lg font-semibold">Your DECA cluster</h2>
      <p className="max-w-[66ch] text-[var(--muted-foreground,#6b7280)]">
        Learn DECA works for any DECA cluster. Pick yours so the tutor, the practice questions it writes and the case studies match your exam. The exam areas come from the questions you import, so import a sample exam for your cluster in the Question bank.
      </p>
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1">
          <span className="block font-medium">Cluster</span>
          <select value={choice} onChange={e => setChoice(e.target.value)} className="rounded-md border bg-transparent px-3 py-2">
            {clusters.map(c => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
            <option value={OTHER}>Another cluster or event…</option>
          </select>
        </label>
        {choice === OTHER && (
          <label className="space-y-1">
            <span className="block font-medium">Name</span>
            <input value={custom} onChange={e => setCustom(e.target.value)} maxLength={60} className="rounded-md border bg-transparent px-3 py-2" />
          </label>
        )}
        <button type="button" onClick={() => void save()} className="rounded-md bg-[var(--primary)] px-4 py-2 font-medium text-white">
          Save
        </button>
      </div>
      {saved && <p role="status" className="font-medium">{saved}</p>}
      {error && <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3">{error}</p>}
    </section>
  )
}
