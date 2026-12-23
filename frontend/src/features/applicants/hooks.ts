import { useCallback, useEffect, useState } from 'react'
import { errorMessage } from '../../shared/api/apiClient'
import { getClientSummary, getJobApplicants, listMyJobs } from './api'
import type { ClientSummary, JobApplicants, MyJobList } from './types'

type Result<T> = { key: string; data: T | null; error: string }

function view<T>(result: Result<T> | null, key: string) {
  const current = result?.key === key ? result : null
  // keep showing what we had while reloading
  return { data: current?.data ?? result?.data ?? null, error: current?.error ?? '', loading: current === null }
}

export function useMyJobs() {
  const [reloadKey, setReloadKey] = useState(0)
  const [result, setResult] = useState<Result<MyJobList> | null>(null)
  const key = String(reloadKey)

  useEffect(() => {
    const request = new AbortController()
    listMyJobs(request.signal)
      .then((data) => setResult({ key, data, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult({ key, data: null, error: errorMessage(cause) })
      })
    return () => request.abort()
  }, [key])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])
  return { ...view(result, key), reload }
}

export function useJobApplicants(jobId: string) {
  const [reloadKey, setReloadKey] = useState(0)
  const [result, setResult] = useState<Result<JobApplicants> | null>(null)
  const key = `${jobId}|${reloadKey}`

  useEffect(() => {
    const request = new AbortController()
    getJobApplicants(jobId, request.signal)
      .then((data) => setResult({ key, data, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult({ key, data: null, error: errorMessage(cause) })
      })
    return () => request.abort()
  }, [key, jobId])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])
  /** After hiring, show the answer from the server straight away. */
  const replace = useCallback((data: JobApplicants) => setResult({ key: `${jobId}|${reloadKey}`, data, error: '' }), [jobId, reloadKey])
  return { ...view(result, key), reload, replace }
}

export function useClientSummary() {
  const [reloadKey, setReloadKey] = useState(0)
  const [result, setResult] = useState<Result<ClientSummary> | null>(null)
  const key = String(reloadKey)

  useEffect(() => {
    const request = new AbortController()
    getClientSummary(request.signal)
      .then((data) => setResult({ key, data, error: '' }))
      .catch((cause: unknown) => {
        if (!request.signal.aborted) setResult({ key, data: null, error: errorMessage(cause) })
      })
    return () => request.abort()
  }, [key])

  const reload = useCallback(() => setReloadKey((value) => value + 1), [])
  return { ...view(result, key), reload }
}
