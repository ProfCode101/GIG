// The search and filter form. It holds no state of its own:
// it shows "filters", reports edits with onChange, and reports "Apply" with onSubmit.

import type { FormEvent } from 'react'
import { initialTaskFilters } from '../service'
import type { TaskCategory, TaskFilters as TaskFiltersValue } from '../types'
import type { Division } from '../../profile'

type JobFiltersProps = {
  filters: TaskFiltersValue
  categories: TaskCategory[]
  divisions: Division[]
  optionsLoading: boolean
  onChange: (filters: TaskFiltersValue) => void
  onSubmit: (event: FormEvent<HTMLFormElement>) => void
  disabled?: boolean
}

// Tailwind styling shared by all inputs and dropdowns.
const fieldClass =
  'mt-2 h-11 w-full rounded-xl border border-[#d7e2de] bg-white px-3 text-sm focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76] disabled:opacity-60'

export function JobFilters({
  filters,
  categories,
  divisions,
  optionsLoading,
  onChange,
  onSubmit,
  disabled = false,
}: JobFiltersProps) {
  // Copy the filters and replace one value.
  function change<K extends keyof TaskFiltersValue>(key: K, value: TaskFiltersValue[K]) {
    onChange({ ...filters, [key]: value })
  }

  // Location dropdowns depend on each other: division -> district -> area.
  const selectedDivision = divisions.find((division) => String(division.id) === filters.divisionId)
  const districts = selectedDivision ? selectedDivision.districts : divisions.flatMap((division) => division.districts)
  const selectedDistrict = districts.find((district) => String(district.id) === filters.districtId)
  const areas = selectedDistrict?.areas ?? []
  const optionsDisabled = disabled || optionsLoading

  return (
    <form onSubmit={onSubmit} className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6">
      {/* Grid of fields: 1 column on phones, 2 on tablets, 4 on large screens. */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {/* Search box */}
        <label className="text-sm font-semibold sm:col-span-2">
          Search jobs
          <input
            type="search"
            maxLength={100}
            placeholder="Search title or description"
            className={fieldClass}
            value={filters.q}
            onChange={(event) => change('q', event.target.value)}
          />
        </label>
        {/* Work type (remote / on-site) */}
        <label className="text-sm font-semibold">
          Work type
          <select className={fieldClass} value={filters.remote} onChange={(event) => change('remote', event.target.value as TaskFiltersValue['remote'])}>
            <option value="any">Remote or on-site</option>
            <option value="remote">Remote</option>
            <option value="onsite">On-site</option>
          </select>
        </label>
        {/* Sort order (values must exist in TaskSort and in the backend SORTS) */}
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
        {/* Budget range, in taka */}
        <label className="text-sm font-semibold">
          Minimum budget (৳)
          <input type="number" min={0} step={1} className={fieldClass} value={filters.minBudget} onChange={(event) => change('minBudget', event.target.value)} />
        </label>
        <label className="text-sm font-semibold">
          Maximum budget (৳)
          <input type="number" min={0} step={1} className={fieldClass} value={filters.maxBudget} onChange={(event) => change('maxBudget', event.target.value)} />
        </label>
        {/* Category dropdown */}
        <label className="text-sm font-semibold">
          Category
          <select className={fieldClass} value={filters.categoryId} onChange={(event) => change('categoryId', event.target.value)} disabled={optionsDisabled}>
            <option value="">{optionsLoading ? 'Loading categories…' : 'All categories'}</option>
            {categories.map((category) => (
              <option key={category.id} value={category.id}>
                {category.parent_id === null ? category.name_en : `— ${category.name_en}`}
              </option>
            ))}
          </select>
        </label>
        {/* Division: changing it clears district and area */}
        <label className="text-sm font-semibold">
          Division
          <select
            className={fieldClass}
            value={filters.divisionId}
            onChange={(event) => onChange({ ...filters, divisionId: event.target.value, districtId: '', areaId: '' })}
            disabled={optionsDisabled}
          >
            <option value="">{optionsLoading ? 'Loading divisions…' : 'All divisions'}</option>
            {divisions.map((division) => <option key={division.id} value={division.id}>{division.name}</option>)}
          </select>
        </label>
        {/* District: changing it clears area */}
        <label className="text-sm font-semibold">
          District
          <select
            className={fieldClass}
            value={filters.districtId}
            onChange={(event) => onChange({ ...filters, districtId: event.target.value, areaId: '' })}
            disabled={optionsDisabled}
          >
            <option value="">All districts</option>
            {districts.map((district) => <option key={district.id} value={district.id}>{district.name}</option>)}
          </select>
        </label>
        {/* Area: disabled until a district is chosen */}
        <label className="text-sm font-semibold">
          Area
          <select
            className={fieldClass}
            value={filters.areaId}
            onChange={(event) => change('areaId', event.target.value)}
            disabled={optionsDisabled || !selectedDistrict}
          >
            <option value="">{selectedDistrict ? 'All areas' : 'Select a district first'}</option>
            {areas.map((area) => <option key={area.id} value={area.id}>{area.name}</option>)}
          </select>
        </label>
      </div>
      {/* Buttons. "Clear filters" only resets the form; "Apply filters" runs the search. */}
      <div className="mt-5 flex flex-wrap items-center gap-3">
        <button type="submit" disabled={disabled} className="inline-flex min-h-11 items-center justify-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#239f76] disabled:cursor-not-allowed disabled:opacity-60">
          Apply filters
        </button>
        <button
          type="button"
          disabled={disabled}
          onClick={() => onChange({ ...initialTaskFilters })}
          className="min-h-11 rounded-xl px-4 text-sm font-semibold text-[#12684f] hover:bg-[#e6f6f1] disabled:opacity-60"
        >
          Clear filters
        </button>
      </div>
    </form>
  )
}
