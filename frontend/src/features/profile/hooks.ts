import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../../shared/api/apiClient'
import { fetchDivisions, fetchProfile, fetchSkillCatalog } from './api'
import type { Division, Profile, Skill } from './types'

type ProfileData = {
  profile: Profile
  skills: Skill[]
  divisions: Division[]
}

type ProfileDataState =
  | { status: 'loading' }
  | { status: 'error' }
  | { status: 'signed_out' }
  | ({ status: 'ready' } & ProfileData)

/** Loads the profile together with the skill catalog and area list it refers to. */
export function useProfileData() {
  const [state, setState] = useState<ProfileDataState>({ status: 'loading' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false

    Promise.all([fetchProfile(), fetchSkillCatalog(), fetchDivisions()])
      .then(([profile, skills, divisions]) => {
        if (!cancelled) setState({ status: 'ready', profile, skills, divisions })
      })
      .catch((error: unknown) => {
        if (cancelled) return
        setState(error instanceof ApiError && error.status === 401 ? { status: 'signed_out' } : { status: 'error' })
      })

    return () => {
      cancelled = true
    }
  }, [attempt])

  const retry = useCallback(() => {
    setState({ status: 'loading' })
    setAttempt((count) => count + 1)
  }, [])

  const replaceProfile = useCallback((profile: Profile) => {
    setState((current) => (current.status === 'ready' ? { ...current, profile } : current))
  }, [])

  return { state, retry, replaceProfile }
}
