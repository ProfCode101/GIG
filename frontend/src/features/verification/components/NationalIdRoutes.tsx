import { useState } from 'react'
import { Outlet } from 'react-router'
import type { NationalIdDraft } from '../types'

export function NationalIdRoutes() {
  const [draft, setDraft] = useState<NationalIdDraft>({ country: 'Bangladesh', name: '', front: null, back: null })

  function updateDraft(change: Partial<NationalIdDraft>) {
    setDraft((current) => ({ ...current, ...change }))
  }

  return <Outlet context={{ draft, updateDraft }} />
}
