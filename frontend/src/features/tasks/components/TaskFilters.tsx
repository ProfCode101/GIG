import type { FormEvent } from 'react'
import type { TaskFilters as TaskFiltersValue } from '../types'

type TaskFiltersProps = {
  filters: TaskFiltersValue
  onChange: (filters: TaskFiltersValue) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  disabled?: boolean
}

const fieldClass =
  'mt-2 h-11 w-full rounded-xl border border-[#d7e2de] bg-white px-3 text-sm focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76] disabled:opacity-60'

export function TaskFilters({ filters, onChange, onSubmit, disabled = false }: TaskFiltersProps) {
  function change<K extends keyof TaskFiltersValue>(key: K, value: TaskFiltersValue[K]) {
    onChange({ ...filters, [key]: value })
  }

  return (
    <form onSubmit={onSubmit} className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <label className="text-sm font-semibold sm:col-span-2">
          Search tasks
          <input
            type="search"
            maxLength={100}
            placeholder="Search title or description"
            className={fieldClass}
            value={filters.q}
            onChange={(event) => change('q', event.target.value)}
          />
        </label>
        <label className="text-sm font-semibold">
          Work type
          <select className={fieldClass} value={filters.remote} onChange={(event) => change('remote', event.target.value as TaskFiltersValue['remote'])}>
            <option value="any">Remote or on-site</option>
            <option value="remote">Remote</option>
            <option value="onsite">On-site</option>
          </select>
        </label>
        <label className="text-sm font-semibold">
          Sort by
          <select className={fieldClass} value={filters.sort} onChange={(event) => change('sort', event.target.value as TaskFiltersValue['sort'])}>
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="budget_high">Highest budget</option>
            <option value="budget_low">Lowest budget</option>
            <option value="deadline">Closing soon</option>
          </select>
        </label>
        <label className="text-sm font-semibold">
          Minimum budget (৳)
          <input type="number" min={0} step={1} className={fieldClass} value={filters.minBudget} onChange={(event) => change('minBudget', event.target.value)} />
        </label>
        <label className="text-sm font-semibold">
          Maximum budget (৳)
          <input type="number" min={0} step={1} className={fieldClass} value={filters.maxBudget} onChange={(event) => change('maxBudget', event.target.value)} />
        </label>
        <label className="text-sm font-semibold">
          Category ID
          <input type="number" min={1} step={1} className={fieldClass} value={filters.categoryId} onChange={(event) => change('categoryId', event.target.value)} />
        </label>
        <label className="text-sm font-semibold">
          District ID
          <input type="number" min={1} step={1} className={fieldClass} value={filters.districtId} onChange={(event) => change('districtId', event.target.value)} />
        </label>
        <label className="text-sm font-semibold">
          Area ID
          <input type="number" min={1} step={1} className={fieldClass} value={filters.areaId} onChange={(event) => change('areaId', event.target.value)} />
        </label>
      </div>
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <button type="submit" disabled={disabled} className="inline-flex min-h-11 items-center justify-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#239f76] disabled:cursor-not-allowed disabled:opacity-60">
          Apply filters
        </button>
        <button
          type="button"
          disabled={disabled}
          onClick={() =>
            onChange({
              q: '',
              categoryId: '',
              districtId: '',
              areaId: '',
              remote: 'any',
              minBudget: '',
              maxBudget: '',
              sort: 'newest',
            })
          }
          className="min-h-11 rounded-xl px-4 text-sm font-semibold text-[#12684f] hover:bg-[#e6f6f1] disabled:opacity-60"
        >
          Clear filters
        </button>
      </div>
    </form>
  )
}
