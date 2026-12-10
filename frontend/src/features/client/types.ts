import type { Skill } from '../profile'

export type TaskCategory = {
  id: number
  parent_id: number | null
  name_en: string
}

export type TaskArea = {
  id: number
  name_en: string
}

export type TaskOptions = {
  categories: TaskCategory[]
  areas: TaskArea[]
  skills: Skill[]
}

export type TaskDurationUnit = 'hours' | 'days' | 'weeks' | 'months'

export type CreateTaskRequest = {
  title: string
  description: string
  category_id: number
  budget_tk: number
  duration_value: number
  duration_unit: TaskDurationUnit
  deadline_at: string
  is_remote: boolean
  area_id: number | null
  skill_ids: number[]
}

export type CreatedTask = {
  id: string
  title: string
  budget_tk: number
  status: string
}
