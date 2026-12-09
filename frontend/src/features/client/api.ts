import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { CreatedTask, CreateTaskRequest, TaskArea, TaskCategory } from './types'

export function getTaskPostingAccount(signal: AbortSignal) {
  return apiGet<{ roles: string[] }>('/auth/me', signal)
}

export async function getTaskOptions(signal: AbortSignal) {
  const [categories, areas] = await Promise.all([
    apiGet<TaskCategory[]>('/catalog/categories', signal),
    apiGet<TaskArea[]>('/locations/areas', signal),
  ])
  return { categories, areas }
}

export function createTask(request: CreateTaskRequest) {
  return apiPost<CreatedTask>('/jobs', request)
}
