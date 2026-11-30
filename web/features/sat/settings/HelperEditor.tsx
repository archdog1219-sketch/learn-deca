'use client'

import React, { useEffect, useState } from 'react'
import { SatApiError, satApi } from '../api'
import type { HelperPreset, Routing } from '../types'

/** Let a free or local model do the quick jobs (hints, short explanations) so they don't use your AI plan. */
export function HelperEditor() {
  const [routing, setRouting] = useState<Routing | null>(null)
  const [presets, setPresets] = useState<HelperPreset[]>([])
  const [preset, setPreset] = useState('')
  const [baseUrl, setBaseUrl] = useState('')
  const [model, setModel] = useState('')
  const [key, setKey] = useState('')
  const [busy, setBusy] = useState(false)
  const [note, setNote] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    void satApi.helperPresets().then(r => setPresets(r.presets)).catch(() => setPresets([]))
    void satApi
      .routing()
      .then(r => {
        setRouting(r)
        setBaseUrl(r.helper?.base_url ?? '')
        setModel(r.helper?.model ?? '')
      })
      .catch(() => setRouting(null))
  }, [])

  const chosen = presets.find(p => p.id === preset)
  const pick = (id: string) => {
    setPreset(id)
    const p = presets.find(x => x.id === id)
    if (p) {
      setBaseUrl(p.base_url)
      setModel(p.model)
    }
  }
  const run = async (what: () => Promise<void>) => {
    setBusy(true)
    setError(null)
    setNote(null)
    try {
      await what()
    } catch (e) {
      setError(e instanceof SatApiError ? e.hint : (e as Error).message)
    } finally {
      setBusy(false)
    }
  }
  const test = () => run(async () => setNote(`It works. The helper answered (${(await satApi.helperTest({ base_url: baseUrl, model, api_key: key })).model}).`))
  const save = () =>
    run(async () => {
      if (!routing) return
      const next = await satApi.saveRouting({ ...routing, helper: { base_url: baseUrl.trim(), model: model.trim(), api_key: key } })
      setRouting(next)
      setKey('')
      setNote('Saved. Hints and short explanations now use the helper, and fall back to your main AI if it is ever unavailable.')
    })
  const remove = () =>
    run(async () => {
      if (!routing) return
      setRouting(await satApi.saveRouting({ ...routing, helper: null }))
      setBaseUrl('')
      setModel('')
      setKey('')
      setPreset('')
      setNote('Helper removed. Everything uses your main AI again.')
    })

  if (!routing) return null
  const active = Boolean(routing.helper?.base_url)
  return (
    <details open={active} className="space-y-3 rounded border px-4 py-3">
      <summary className="cursor-pointer text-sm font-medium">Save your AI plan: let a free helper do the quick jobs {active ? '(on)' : ''}</summary>
      <div className="space-y-3 pt-3 text-sm">
        <p className="max-w-[66ch] text-[var(--muted-foreground,#6b7280)]">
          Hints and short explanations are small jobs. A free or local model can do them, so they use none of your AI plan. Case feedback, new questions and anything harder always use your main AI. If the helper is ever down, your main AI answers instead.
        </p>
        <label className="block space-y-1">
          <span className="font-medium">Start from</span>
          <select value={preset} onChange={e => pick(e.target.value)} className="block rounded-md border bg-transparent px-3 py-2">
            <option value="">Choose a free option…</option>
            {presets.map(p => (
              <option key={p.id} value={p.id}>
                {p.label}
              </option>
            ))}
          </select>
        </label>
        {chosen && <p className="text-[var(--muted-foreground,#6b7280)]">{chosen.help}</p>}
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="space-y-1">
            <span className="block font-medium">Web address of the helper</span>
            <input value={baseUrl} onChange={e => setBaseUrl(e.target.value)} className="w-full rounded-md border bg-transparent px-3 py-2" placeholder="http://localhost:11434/v1" />
          </label>
          <label className="space-y-1">
            <span className="block font-medium">Helper name</span>
            <input value={model} onChange={e => setModel(e.target.value)} className="w-full rounded-md border bg-transparent px-3 py-2" placeholder="gemma3:4b" />
          </label>
        </div>
        <label className="block space-y-1">
          <span className="block font-medium">Key {routing.helper?.api_key_set ? '(one is saved; leave empty to keep it)' : '(only if the server needs one)'}</span>
          <input type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} className="w-full max-w-md rounded-md border bg-transparent px-3 py-2" />
        </label>
        <div className="flex flex-wrap gap-2">
          <button type="button" disabled={busy || !baseUrl.trim() || !model.trim()} onClick={() => void test()} className="rounded-md border px-3 py-2">
            Test it
          </button>
          <button type="button" disabled={busy || !baseUrl.trim() || !model.trim()} onClick={() => void save()} className="rounded-md bg-[var(--primary)] px-3 py-2 font-medium text-white disabled:opacity-50">
            Save
          </button>
          {active && (
            <button type="button" disabled={busy} onClick={() => void remove()} className="rounded-md border px-3 py-2">
              Remove helper
            </button>
          )}
        </div>
        {note && <p role="status" className="font-medium">{note}</p>}
        {error && (
          <p role="alert" className="rounded-md border border-red-500/40 bg-red-500/10 p-3">
            {error}
          </p>
        )}
      </div>
    </details>
  )
}
