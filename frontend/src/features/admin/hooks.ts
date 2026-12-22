import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../shared/api/apiClient'
import { getVerificationRequest, listVerificationQueue } from './api'
import type { QueueResponse, RequestDetail, VerificationStatus } from './types'

const pageSize = 20

type Result<T> = { key: string; data: T | null; error: string }

export function useVerificationQueue(status: VerificationStatus, search: string, offset: number) {
  const [reloadKey, setReloadKey] = useState(0)
  const [result, setResult] = useState<Result<QueueResponse> | null>(null)
  const key = `${status}|${search}|${offset}|${reloadKey}`

  useEffect(() => {
    const request = new AbortController()
    listVerificationQueue({ status, q: search, offset, limit: pageSize }, request.signal)
      .then((data) => setResult({ key, data, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult((previous) => ({ key, data: previous?.data ?? null, error: errorMessage(cause) }))
      })
    return () => request.abort()
  }, [key, status, search, offset])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])
  return {
    // Keep showing the previous page while the next one loads.
    data: result?.data ?? null,
    loading: result?.key !== key,
    error: result?.key === key ? result.error : '',
    reload,
    pageSize,
  }
}

export function useVerificationRequest(userId: string) {
  const [reloadKey, setReloadKey] = useState(0)
  const [result, setResult] = useState<Result<RequestDetail> | null>(null)
  const key = `${userId}|${reloadKey}`

  useEffect(() => {
    const request = new AbortController()
    getVerificationRequest(userId, request.signal)
      .then((data) => setResult({ key, data, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult({ key, data: null, error: errorMessage(cause) })
      })
    return () => request.abort()
  }, [key, userId])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])
  const sameUser = result?.key.startsWith(`${userId}|`)
  return {
    // After a decision, keep the old details on screen until the new ones arrive.
    detail: sameUser ? result?.data ?? null : null,
    error: result?.key === key ? result.error : '',
    reload,
  }
}
