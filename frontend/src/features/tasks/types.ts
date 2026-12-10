import type { OfferStatus } from '../offers/types'

export type TaskSort = 'newest' | 'oldest' | 'budget_high' | 'budget_low' | 'deadline'

export type TaskFilters = {
  q: string
  categoryId: string
  districtId: string
  areaId: string
  remote: 'any' | 'remote' | 'onsite'
  minBudget: string
  maxBudget: string
  sort: TaskSort
}

export type TaskQuery = {
  q?: string
  category_id?: number
  district_id?: number
  area_id?: number
  remote?: boolean
  min_budget_taka?: number
  max_budget_taka?: number
  sort?: TaskSort
  limit?: number
  offset?: number
}

export type TaskSummary = {
  id: string
  title: string
  summary: string
  budget_taka: number
  duration_value: number
  duration_unit: string
  deadline_at: string
  is_remote: boolean
  category_id: number
  category_name: string
  district_name: string | null
  area_name: string | null
  applications: string
  posted_at: string
}

export type TaskListResponse = {
  items: TaskSummary[]
  total: number
  limit: number
  offset: number
}

export type TaskSkill = {
  id: number
  name: string
}

export type MyApplicationBrief = {
  application_id: string
  status: OfferStatus
}

export type TaskDetail = TaskSummary & {
  description: string
  skills: TaskSkill[]
  my_application: MyApplicationBrief | null
}
