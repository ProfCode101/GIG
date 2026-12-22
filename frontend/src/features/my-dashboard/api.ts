import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { WorkerDashboard } from './types'

export function getWorkerDashboard(signal?: AbortSignal): Promise<WorkerDashboard> {
  return apiGet('/dashboard/worker', signal)
}

/** The worker tasks module's own withdraw endpoint (a teammate's, used as it is). */
export function withdrawApplication(applicationId: string): Promise<unknown> {
  return apiPost(`/worker/applications/${encodeURIComponent(applicationId)}/withdraw`)
}
