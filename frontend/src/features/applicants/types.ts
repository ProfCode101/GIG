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
