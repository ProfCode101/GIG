import type { JobFilters, JobRead, TaskFilters, TaskQuery } from './types'

export const initialTaskFilters: TaskFilters = {
  q: '',
  categoryId: '',
  divisionId: '',
  districtId: '',
  areaId: '',
  remote: 'any',
  minBudget: '',
  maxBudget: '',
  sort: 'newest',
}

export const initialJobFilters: JobFilters = {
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

function optionalPositiveNumber(value: string): number | undefined {
  if (!value) return undefined
  const parsed = Number(value)
  return Number.isInteger(parsed) && parsed > 0 ? parsed : undefined
}

function matchesNumberFilter(value: string, candidate: number | null): boolean {
  if (!value) return true
  const parsed = Number(value)
  return Number.isInteger(parsed) && candidate === parsed
}

function matchesBudgetRange(job: JobRead, filters: JobFilters): boolean {
  const minimum = filters.minBudget ? Number(filters.minBudget) : undefined
  const maximum = filters.maxBudget ? Number(filters.maxBudget) : undefined
  return (
    (minimum === undefined || (Number.isFinite(minimum) && job.budget_tk >= minimum)) &&
    (maximum === undefined || (Number.isFinite(maximum) && job.budget_tk <= maximum))
  )
}

export function filterJobs(jobs: JobRead[], filters: JobFilters): JobRead[] {
  const search = filters.q.trim().toLocaleLowerCase()
  const filtered = jobs.filter((job) => {
    const matchesSearch =
      !search ||
      job.title.toLocaleLowerCase().includes(search) ||
      job.description.toLocaleLowerCase().includes(search)
    const matchesRemote =
      filters.remote === 'any' ||
      (filters.remote === 'remote' ? job.is_remote : !job.is_remote)

    return (
      job.status === 'posted' &&
      matchesSearch &&
      matchesRemote &&
      matchesNumberFilter(filters.categoryId, job.category_id) &&
      matchesNumberFilter(filters.districtId, job.district_id) &&
      matchesNumberFilter(filters.areaId, job.area_id) &&
      matchesBudgetRange(job, filters)
    )
  })

  return filtered.sort((left, right) => {
    switch (filters.sort) {
      case 'oldest':
        return Date.parse(left.created_at) - Date.parse(right.created_at)
      case 'budget_high':
        return right.budget_tk - left.budget_tk
      case 'budget_low':
        return left.budget_tk - right.budget_tk
      case 'deadline':
        return Date.parse(left.deadline_at) - Date.parse(right.deadline_at)
      case 'newest':
      default:
        return Date.parse(right.created_at) - Date.parse(left.created_at)
    }
  })
}

export function toTaskQuery(filters: TaskFilters, offset: number, limit: number): TaskQuery {
  return {
    q: filters.q.trim() || undefined,
    category_id: optionalPositiveNumber(filters.categoryId),
    division_id: optionalPositiveNumber(filters.divisionId),
    district_id: optionalPositiveNumber(filters.districtId),
    area_id: optionalPositiveNumber(filters.areaId),
    remote: filters.remote === 'any' ? undefined : filters.remote === 'remote',
    min_budget_taka: optionalNumber(filters.minBudget),
    max_budget_taka: optionalNumber(filters.maxBudget),
    sort: filters.sort,
    limit,
    offset,
  }
}
