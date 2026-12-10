import { apiGet, apiPost } from '../../shared/api/apiClient'
import { fetchSkillCatalog } from '../profile'
import type { CreatedTask, CreateTaskRequest, TaskArea, TaskCategory } from './types'

export function getTaskPostingAccount(signal: AbortSignal) {
  return apiGet<{ roles: string[] }>('/auth/me', signal)
}

export async function getTaskOptions(signal: AbortSignal) {
  const [categories, areas, skills] = await Promise.all([
    apiGet<TaskCategory[]>('/catalog/categories', signal),
    apiGet<TaskArea[]>('/locations/areas', signal),
    fetchSkillCatalog(signal),
  ])
  return { categories, areas, skills }
}

export function createTask(request: CreateTaskRequest) {
  return apiPost<CreatedTask>('/jobs', request)
}
