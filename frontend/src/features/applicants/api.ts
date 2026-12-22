import { apiGet, apiPost } from '../../shared/api/apiClient'
import type { HireResult, JobApplicants, MyJobList } from './types'

export function listMyJobs(signal?: AbortSignal): Promise<MyJobList> {
  return apiGet('/client/jobs?limit=50', signal)
}

export function getJobApplicants(jobId: string, signal?: AbortSignal): Promise<JobApplicants> {
  return apiGet(`/client/jobs/${encodeURIComponent(jobId)}/applicants`, signal)
}

export function hireApplicant(jobId: string, proposalId: string): Promise<HireResult> {
  return apiPost(`/client/jobs/${encodeURIComponent(jobId)}/applicants/${encodeURIComponent(proposalId)}/hire`)
}
