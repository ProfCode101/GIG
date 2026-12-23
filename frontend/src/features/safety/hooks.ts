import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../shared/api/apiClient'

type Result<T> = { key: string; data: T | null; error: string }

/**
 * Loads data for `key` and reloads when the key changes or reload() is called.
 * While a new key loads, the previous data stays on screen.
 */
export function useLoad<T>(key: string, load: (signal: AbortSignal) => Promise<T>, enabled = true) {
  const [reloadKey, setReloadKey] = useState(0)
  const [result, setResult] = useState<Result<T> | null>(null)
  const fullKey = `${key}|${reloadKey}`

  useEffect(() => {
    if (!enabled) return
    const request = new AbortController()
    load(request.signal)
      .then((data) => setResult({ key: fullKey, data, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult((previous) => ({ key: fullKey, data: previous?.data ?? null, error: errorMessage(cause) }))
      })
    return () => request.abort()
    // load is recreated on every render; fullKey says when to load again
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fullKey, enabled])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])
  return {
    data: result?.data ?? null,
    error: result?.key === fullKey ? result.error : '',
    loading: enabled && result?.key !== fullKey,
    reload,
    setData: (data: T) => setResult({ key: fullKey, data, error: '' }),
  }
}
