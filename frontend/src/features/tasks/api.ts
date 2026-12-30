// Calls to the backend. apiGet (shared/api/apiClient) sends the request with the login token.

import { apiGet } from '../../shared/api/apiClient'
import { fetchDivisions } from '../profile'
import type { JobListResponse, JobQuery, JobRead, TaskDetail, TaskFilterOptions, TaskListResponse, TaskQuery } from './types'

// GET /worker/tasks?q=...&sort=... : the job list.
// Empty filters are left out of the URL.
export async function listTasks(query: TaskQuery): Promise<TaskListResponse> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null) {
      params.set(key, String(value))
    }
  }
  const suffix = params.size ? `?${params.toString()}` : ''
  return apiGet(`/worker/tasks${suffix}`)
}

// GET /worker/tasks/{jobId} : one job.
export function getTask(jobId: string): Promise<TaskDetail> {
  return apiGet(`/worker/tasks/${encodeURIComponent(jobId)}`)
}

// Loads categories and divisions for the dropdowns, both at the same time.
export async function getTaskFilterOptions(signal?: AbortSignal): Promise<TaskFilterOptions> {
  const [categories, divisions] = await Promise.all([
    apiGet<TaskFilterOptions['categories']>('/catalog/categories', signal),
    fetchDivisions(signal),
  ])
  return { categories, divisions }
}

// NOT USED by the Find Work pages (listJobs and getJob).
export async function listJobs(query: JobQuery): Promise<JobListResponse> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null) {
      params.set(key, String(value))
    }
  }
  const suffix = params.size ? `?${params.toString()}` : ''
  return apiGet(`/jobs${suffix}`)
}

export function getJob(jobId: string): Promise<JobRead> {
  return apiGet(`/jobs/${encodeURIComponent(jobId)}`)
}
