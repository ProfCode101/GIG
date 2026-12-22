export type MyJob = {
  id: string
  title: string
  status: 'posted' | 'funded' | 'assigned' | 'in_progress' | 'completed' | 'payment_released' | 'disputed' | 'cancelled'
  category: string | null
  budget_taka: number
  duration_value: number
  duration_unit: string
  is_remote: boolean
  area: string | null
  posted_at: string
  hire_by_at: string
  pending_applicants: number
  total_applicants: number
  hired_worker: { user_id: string; full_name: string } | null
  moderation_status: string | null
}

export type MyJobList = { items: MyJob[]; total: number }

export type Applicant = {
  proposal_id: string
  status: 'pending' | 'accepted' | 'rejected'
  rejection_reason: string | null
  worker_id: string
  full_name: string
  verified: boolean
  rating_average: number | null
  rating_count: number
  completed_tasks: number
  skills: string[]
  message: string
  price_taka: number
  delivery_value: number
  delivery_unit: string
  applied_at: string
  can_hire: boolean
}

export type JobApplicants = {
  job: MyJob
  can_hire: boolean
  hiring_closed_reason: string | null
  applicants: Applicant[]
}

export type HireResult = JobApplicants & { notified: number }

export type ClientSummary = {
  active_projects: number
  funded_projects: number
  in_progress_projects: number
  tasks_posted: number
  tasks_completed: number
  spent_taka: number
  new_proposals: number
  busiest_job: { job_id: string; title: string; pending: number } | null
  in_escrow_taka: number
  escrow_jobs: { job_id: string; title: string; amount_taka: number }[]
  activity: { at: string; kind: 'proposal' | 'hired' | 'funded' | 'completed' | 'review'; text: string; job_id: string | null }[]
}
