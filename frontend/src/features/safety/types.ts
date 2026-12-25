export type ReportReason = 'harassment' | 'scam' | 'fake_profile' | 'inappropriate_content' | 'other'
export type ReportStatus = 'open' | 'resolved' | 'dismissed'
export type ActivityGroup = 'client' | 'worker' | 'payments' | 'reviews' | 'safety' | 'account'

export type Relationship = {
  blocked_by_me: boolean
  blocked_me: boolean
  open_report: boolean
  shared_jobs: { job_id: string; title: string }[]
}

export type BlockedUser = { user_id: string; full_name: string; blocked_at: string }

export type ReportBody = {
  reported_user_id: string
  reason: ReportReason
  details: string
  job_id?: string | null
}

export type ActivityItem = {
  at: string
  kind: string
  group: ActivityGroup
  title: string
  detail: string | null
  amount_taka: number | null
  link: string | null
}

export type ActivityPage = {
  items: ActivityItem[]
  total: number
  limit: number
  offset: number
  counts: Record<ActivityGroup, number>
}

export type ActivityQuery = { group: ActivityGroup | null; from: string; to: string }

// ---------- admins ----------

export type Person = { user_id: string; full_name: string; email: string | null; account_status: string }

export type AdminReport = {
  id: string
  reason: ReportReason
  details: string
  status: ReportStatus
  created_at: string
  reporter: Person
  reported: Person
  reports_against_reported: number
  job_id: string | null
  job_title: string | null
  handled_at: string | null
  handled_by_name: string | null
  handling_note: string | null
  /** Where the member reported from: a profile menu or a job chat. */
  source: 'profile' | 'chat'
  /** The chat message the report is about, if one was chosen. */
  message: { id: string; body: string | null; sent_at: string; hidden: boolean } | null
}

export type ChatTranscriptMessage = {
  id: string
  sender_name: string
  is_reported_member: boolean
  body: string
  created_at: string
  hidden: boolean
  hidden_reason: string | null
}

export type ChatTranscript = {
  report_id: string
  job_title: string | null
  reported_message_id: string | null
  messages: ChatTranscriptMessage[]
}

export type AdminReportList = { items: AdminReport[]; total: number; counts: Record<ReportStatus, number> }

export type AccountStatus = 'active' | 'suspended'

export type AdminMember = {
  user_id: string
  full_name: string
  email: string | null
  phone: string | null
  account_status: AccountStatus
  verification_status: string
  roles: string[]
  registered_at: string
  open_reports: number
  is_admin: boolean
  suspension_reason: string | null
  suspended_at: string | null
}

export type AdminMemberList = { items: AdminMember[]; total: number; counts: Record<AccountStatus, number> }
