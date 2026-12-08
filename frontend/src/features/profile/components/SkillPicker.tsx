import { useState } from 'react'
import { maxSkillsPerWorker } from '../api'
import type { Skill } from '../types'

type SkillPickerProps = {
  catalog: Skill[]
  selected: number[]
  /** True when the skill limit is reached, so no more can be added. */
  full: boolean
  onToggle: (id: number) => void
}

export function SkillPicker({ catalog, selected, full, onToggle }: SkillPickerProps) {
  const [query, setQuery] = useState('')
  const search = query.trim().toLowerCase()
  const matches = catalog.filter(
    (skill) =>
      !selected.includes(skill.id) &&
      (!search || skill.name.toLowerCase().includes(search) || skill.category.toLowerCase().includes(search)),
  )
  const groups = new Map<string, Skill[]>()
  for (const skill of matches) {
    groups.set(skill.category, [...(groups.get(skill.category) ?? []), skill])
  }

  return (
    <div className="mt-6">
      <label htmlFor="skill-search" className="text-sm font-semibold">
        Add skills
      </label>
      <input
        id="skill-search"
        type="search"
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        placeholder="Search skills or categories, e.g. “tutoring”"
        aria-describedby="skill-search-help"
        className="mt-2 block h-[50px] w-full rounded-xl border border-[#d7e2de] bg-white px-3.5 text-sm placeholder:text-[#7c938c] focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]"
      />
      <p id="skill-search-help" aria-live="polite" className="mt-2 text-xs text-[#526d65]">
        {full
          ? `You’ve reached the limit of ${maxSkillsPerWorker} skills. Remove one to add another.`
          : `${matches.length} ${matches.length === 1 ? 'skill' : 'skills'} available.`}
      </p>

      <div className="mt-3 max-h-72 space-y-4 overflow-y-auto rounded-xl border border-[#d7e2de] bg-[#f2f6f5] p-4">
        {matches.length === 0 && <p className="text-sm text-[#526d65]">No skills match “{query}”.</p>}
        {[...groups].map(([category, skills]) => (
          <div key={category}>
            <h4 className="text-xs font-semibold tracking-wide text-[#526d65] uppercase">{category}</h4>
            <ul className="mt-2 flex flex-wrap gap-2">
              {skills.map((skill) => (
                <li key={skill.id}>
                  <button
                    type="button"
                    onClick={() => onToggle(skill.id)}
                    disabled={full}
                    aria-label={`Add ${skill.name}`}
                    className="cursor-pointer rounded-full border border-[#d7e2de] bg-white px-3.5 py-1.5 text-sm hover:border-[#2bad80] hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    + {skill.name}
                  </button>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </div>
  )
}
