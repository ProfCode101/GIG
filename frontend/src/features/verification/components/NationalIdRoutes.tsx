import { useState } from 'react'
import { Outlet } from 'react-router'
import type { AnalyzedCard, NationalIdDraft } from '../types'

export function NationalIdRoutes() {
  const [draft, setDraft] = useState<NationalIdDraft>({ front: null, back: null })

  const [card, setCard] = useState<AnalyzedCard | null>(null)

  function updateDraft(change: Partial<NationalIdDraft>) {
    setCard(null)
    setDraft((current) => ({ ...current, ...change }))
  }

  return <Outlet context={{ draft, updateDraft, card, setCard }} />
}
