import { apiGet } from '../../shared/api/apiClient'
import type { TaskDetail, TaskListResponse, TaskQuery } from './types'

export async function listTasks(query: TaskQuery): Promise<TaskListResponse> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query)) {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  }
  const suffix = params.size ? `?${params.toString()}` : ''
  return apiGet(`/worker/tasks${suffix}`)
}

export function getTask(jobId: string): Promise<TaskDetail> {
  return apiGet(`/worker/tasks/${encodeURIComponent(jobId)}`)
}
