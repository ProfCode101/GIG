// State and data loading for the pages.
// useTaskFilterOptions : dropdown choices
// useTaskBrowser       : job list, filters, pages   (the main one)
// useTaskDetail        : one job
// useJobBrowser and useJobDetail are NOT used by the Find Work pages.

import { useCallback, useEffect, useState } from 'react'
import { getJob, getTask, getTaskFilterOptions, listJobs, listTasks } from './api'
import { filterJobs, initialJobFilters, initialTaskFilters, toTaskQuery } from './service'
import type { JobListResponse, JobRead, TaskDetail, TaskFilterOptions, TaskListResponse } from './types'

// Jobs per page. The backend allows at most 50.
const pageSize = 20
const emptyTasks: TaskListResponse = { items: [], total: 0, limit: pageSize, offset: 0 }
const emptyTaskFilterOptions: TaskFilterOptions = { categories: [], divisions: [] }

// Loads the dropdown choices once, and again if retry() is called.
export function useTaskFilterOptions() {
  const [options, setOptions] = useState(emptyTaskFilterOptions)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    const request = new AbortController()
    getTaskFilterOptions(request.signal)
      .then((result) => {
        setOptions(result)
        setError('')
      })
      .catch((requestError: unknown) => {
        if (request.signal.aborted) return
        setOptions(emptyTaskFilterOptions)
        setError(requestError instanceof Error ? requestError.message : 'Unable to load filter options.')
      })
      .finally(() => {
        if (!request.signal.aborted) setLoading(false)
      })

    return () => request.abort()
  }, [attempt])

  const retry = useCallback(() => {
    setLoading(true)
    setError('')
    setAttempt((current) => current + 1)
  }, [])

  return { ...options, loading, error, retry }
}

// Everything BrowseJobsPage needs.
export function useTaskBrowser() {
  // filters = what is in the form now; appliedFilters = what was actually searched.
  const [filters, setFilters] = useState(initialTaskFilters)
  const [appliedFilters, setAppliedFilters] = useState(initialTaskFilters)
  // offset = how many jobs to skip (0 = page 1).
  const [offset, setOffset] = useState(0)
  const [tasks, setTasks] = useState(emptyTasks)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  // Changing this number forces a new fetch with the same filters.
  const [refreshKey, setRefreshKey] = useState(0)

  // Fetches the jobs on first load and whenever the list at the bottom of this effect changes.
  // "active" is set to false on cleanup, so a late, outdated reply is ignored.
  useEffect(() => {
    let active = true
    listTasks(toTaskQuery(appliedFilters, offset, pageSize))
      .then((result) => {
        if (active) setTasks(result)
      })
      .catch((requestError: unknown) => {
        if (active) {
          setTasks(emptyTasks)
          setError(requestError instanceof Error ? requestError.message : 'Unable to load tasks.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [appliedFilters, offset, refreshKey])

  // "Apply filters" button: go back to page 1 and search with the form values.
  const applyFilters = useCallback(() => {
    setLoading(true)
    setError('')
    setOffset(0)
    setAppliedFilters({ ...filters })
  }, [filters])

  // Previous and Next buttons.
  const setPageOffset = useCallback((nextOffset: number) => {
    setLoading(true)
    setError('')
    setOffset(nextOffset)
  }, [])

  // "Refresh results" button.
  const refresh = useCallback(() => {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }, [])

  // Whatever is returned here is what the page can use.
  return {
    filters,
    setFilters,
    applyFilters,
    tasks,
    loading,
    error,
    offset,
    pageSize,
    setOffset: setPageOffset,
    refresh,
  }
}

// Loads one job; runs again if jobId changes.
export function useTaskDetail(jobId: string) {
  const [task, setTask] = useState<TaskDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    getTask(jobId)
      .then((result) => {
        if (active) setTask(result)
      })
      .catch((requestError: unknown) => {
        if (active) {
          setTask(null)
          setError(requestError instanceof Error ? requestError.message : 'Unable to load task details.')
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [jobId, refreshKey])

  const refresh = useCallback(() => {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }, [])
  return { task, loading, error, refresh }
}

// ---- NOT USED by the Find Work pages from here to the end. ----
const emptyJobs: JobListResponse = []

export function useJobBrowser() {
  const [filters, setFilters] = useState(initialJobFilters)
  const [appliedFilters, setAppliedFilters] = useState(initialJobFilters)
  const [offset, setOffset] = useState(0)
  const [jobs, setJobs] = useState<JobListResponse>(emptyJobs)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)
  const pageSize = 20
  const fetchSize = 100

  useEffect(() => {
    let active = true
    async function fetchJobs() {
      try {
        const allJobs: JobRead[] = []
        let currentOffset = 0
        let result: JobListResponse
        do {
          result = await listJobs({ limit: fetchSize, offset: currentOffset })
          allJobs.push(...result)
          currentOffset += result.length
        } while (active && result.length === fetchSize)

        if (active) setJobs(allJobs)
      } catch (requestError: unknown) {
        if (active) {
          setJobs(emptyJobs)
          setError(requestError instanceof Error ? requestError.message : 'Unable to load jobs.')
        }
      } finally {
        if (active) setLoading(false)
      }
    }

    fetchJobs()

    return () => {
      active = false
    }
  }, [refreshKey])

  const applyFilters = useCallback(() => {
    setError('')
    setOffset(0)
    setAppliedFilters({ ...filters })
  }, [filters])

  const setPageOffset = useCallback((nextOffset: number) => {
    setOffset(Math.max(0, nextOffset))
  }, [])

  const refresh = useCallback(() => {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }, [])

  const filteredJobs = filterJobs(jobs, appliedFilters)
  const lastPageOffset = Math.max(0, Math.ceil(filteredJobs.length / pageSize) - 1) * pageSize
  const currentOffset = Math.min(offset, lastPageOffset)
  return {
    filters,
    setFilters,
    applyFilters,
    jobs: filteredJobs.slice(currentOffset, currentOffset + pageSize),
    total: filteredJobs.length,
    loading,
    error,
    offset: currentOffset,
    pageSize,
    hasNextPage: currentOffset + pageSize < filteredJobs.length,
    setOffset: setPageOffset,
    refresh,
  }
}

export function useJobDetail(jobId: string) {
  const [result, setResult] = useState<{
    jobId: string
    refreshKey: number
    job: JobRead | null
    error: string
  } | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)

  useEffect(() => {
    let active = true
    getJob(jobId)
      .then((result) => {
        if (active) setResult({ jobId, refreshKey, job: result, error: '' })
      })
      .catch((requestError: unknown) => {
        if (active) {
          setResult({
            jobId,
            refreshKey,
            job: null,
            error: requestError instanceof Error ? requestError.message : 'Unable to load job details.',
          })
        }
      })

    return () => {
      active = false
    }
  }, [jobId, refreshKey])

  const refresh = useCallback(() => {
    setRefreshKey((current) => current + 1)
  }, [])

  const hasCurrentResult = result?.jobId === jobId && result.refreshKey === refreshKey
  return {
    job: hasCurrentResult ? result.job : null,
    loading: !hasCurrentResult,
    error: hasCurrentResult ? result.error : '',
    refresh,
  }
}
