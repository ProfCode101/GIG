export type ApplicationStatus = 'pending' | 'accepted' | 'rejected'

export type WorkerDashboard = {
  earnings: {
    this_month_taka: number
    last_month_taka: number
    change_percent: number | null
    total_taka: number
    pending_in_escrow_taka: number
  }
  earnings_by_month: { month: string; amount_taka: number }[]
  active_work: {
    job_id: string
    title: string
    status: 'assigned' | 'in_progress' | 'completed' | 'disputed'
    is_remote: boolean
    area: string | null
    duration_value: number
    duration_unit: string
    secured_taka: number
    due_at: string | null
    client: { user_id: string; full_name: string; verified: boolean }
  }[]
  next_delivery_at: string | null
  applications: {
    id: string
    job_id: string
    title: string
    is_remote: boolean
    area: string | null
    duration_value: number
    duration_unit: string
    bid_taka: number
    status: ApplicationStatus
    rejection_reason: string | null
    applied_at: string
  }[]
  pending_applications: number
  profile: {
    user_id: string
    full_name: string
    verified: boolean
    location: string | null
    completeness_percent: number
    missing: string[]
  }
  reputation: {
    rating_average: number | null
    rating_count: number
    completed_projects: number
    on_time_delivery: string
  }
}

export type ActiveWork = WorkerDashboard['active_work'][number]
export type Application = WorkerDashboard['applications'][number]
