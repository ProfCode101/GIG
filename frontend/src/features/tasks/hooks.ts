import { useCallback, useEffect, useState } from 'react'
import { getTask, listTasks } from './api'
import { initialTaskFilters, toTaskQuery } from './service'
import type { TaskDetail, TaskListResponse } from './types'

const pageSize = 20

const emptyTasks: TaskListResponse = { items: [], total: 0, limit: pageSize, offset: 0 }
export function useTaskBrowser() {
  const [filters, setFilters] = useState(initialTaskFilters)
  const [appliedFilters, setAppliedFilters] = useState(initialTaskFilters)
  const [offset, setOffset] = useState(0)
  const [tasks, setTasks] = useState(emptyTasks)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [refreshKey, setRefreshKey] = useState(0)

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

  const applyFilters = useCallback(() => {
    setLoading(true)
    setError('')
    setOffset(0)
    setAppliedFilters({ ...filters })
  }, [filters])

  const setPageOffset = useCallback((nextOffset: number) => {
    setLoading(true)
    setError('')
    setOffset(nextOffset)
  }, [])

  const refresh = useCallback(() => {
    setLoading(true)
    setError('')
    setRefreshKey((current) => current + 1)
  }, [])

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
