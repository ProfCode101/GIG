import type { OfferStatus } from '../offers/types'
import type { Division } from '../profile'

export type TaskSort = 'newest' | 'oldest' | 'budget_high' | 'budget_low' | 'deadline'

export type TaskFilters = {
  q: string
  categoryId: string
  divisionId: string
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
  division_id?: number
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

export type TaskCategory = {
  id: number
  parent_id: number | null
  name_en: string
}

export type TaskFilterOptions = {
  categories: TaskCategory[]
  divisions: Division[]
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

export type JobDurationUnit = 'hours' | 'days' | 'weeks' | 'months'

export type JobQuery = {
  limit?: number
  offset?: number
}

export type JobSort = 'newest' | 'oldest' | 'budget_high' | 'budget_low' | 'deadline'

export type JobFilters = {
  q: string
  categoryId: string
  districtId: string
  areaId: string
  remote: 'any' | 'remote' | 'onsite'
  minBudget: string
  maxBudget: string
  sort: JobSort
}

export type JobCreate = {
  category_id: number
  title: string
  description: string
  budget_tk: number
  duration_value: number
  duration_unit: JobDurationUnit
  deadline_at: string
  is_remote?: boolean
  area_id?: number | null
  skill_ids?: number[]
}

export type JobUpdate = {
  category_id?: number | null
  title?: string | null
  description?: string | null
  budget_tk?: number | null
  duration_value?: number | null
  duration_unit?: JobDurationUnit | null
  deadline_at?: string | null
  is_remote?: boolean | null
  area_id?: number | null
  skill_ids?: number[] | null
}

export type JobRead = {
  id: string
  client_user_id: string
  category_id: number
  title: string
  description: string
  budget_tk: number
  duration_value: number
  duration_unit: JobDurationUnit
  deadline_at: string
  is_remote: boolean
  area_id: number | null
  district_id: number | null
  division_id: number | null
  skill_ids: number[]
  status: string
  created_at: string
  updated_at: string
}

export type JobListResponse = JobRead[]
