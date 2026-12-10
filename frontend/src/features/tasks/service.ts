import type { TaskFilters, TaskQuery } from './types'

export const initialTaskFilters: TaskFilters = {
  q: '',
  categoryId: '',
  districtId: '',
  areaId: '',
  remote: 'any',
  minBudget: '',
  maxBudget: '',
  sort: 'newest',
}

function optionalNumber(value: string): number | undefined {
  if (!value) return undefined
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed >= 0 ? parsed : undefined
}

export function toTaskQuery(filters: TaskFilters, offset: number, limit: number): TaskQuery {
  return {
    q: filters.q.trim() || undefined,
    category_id: optionalNumber(filters.categoryId),
    district_id: optionalNumber(filters.districtId),
    area_id: optionalNumber(filters.areaId),
    remote: filters.remote === 'any' ? undefined : filters.remote === 'remote',
    min_budget_taka: optionalNumber(filters.minBudget),
    max_budget_taka: optionalNumber(filters.maxBudget),
    sort: filters.sort,
    limit,
    offset,
  }
}
