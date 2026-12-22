import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../shared/api/apiClient'
import { getWorkerDashboard } from './api'
import type { WorkerDashboard } from './types'

type Result = { key: string; data: WorkerDashboard | null; error: string }

/** Loads the worker dashboard. Skipped (enabled = false) for people without a worker profile. */
export function useWorkerDashboard(enabled: boolean) {
  const [reloadKey, setReloadKey] = useState(0)
  const [result, setResult] = useState<Result | null>(null)
  const key = `${enabled}|${reloadKey}`

  useEffect(() => {
    if (!enabled) return
    const request = new AbortController()
    getWorkerDashboard(request.signal)
      .then((data) => setResult({ key, data, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult({ key, data: null, error: errorMessage(cause) })
      })
    return () => request.abort()
  }, [key, enabled])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])
  const current = result?.key === key ? result : null
  return {
    data: current?.data ?? result?.data ?? null, // keep showing the old numbers while reloading
    error: current?.error ?? '',
    loading: enabled && current === null,
    reload,
  }
}
