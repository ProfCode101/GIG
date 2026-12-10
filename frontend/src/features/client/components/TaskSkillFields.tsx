import type { Skill } from '../../profile'

const maxSkills = 5

type TaskSkillFieldsProps = {
  skills: Skill[]
  selected: Skill[]
  onChange: (ids: number[]) => void
}

export function TaskSkillFields({ skills, selected, onChange }: TaskSkillFieldsProps) {
  const selectedIds = selected.map(({ id }) => id)
  const available = skills.filter(({ id }) => !selectedIds.includes(id))
  const full = selectedIds.length >= maxSkills

  return (
    <div>
      <label htmlFor="task-skill-picker" className="text-sm font-semibold">Skills you’re looking for</label>
      {selected.length > 0 && (
        <ul aria-label="Selected job skills" className="mt-2 flex flex-wrap gap-2">
          {selected.map(({ id, name }) => (
            <li key={id}>
              <button
                type="button"
                aria-label={`Remove ${name}`}
                onClick={() => onChange(selectedIds.filter((skillId) => skillId !== id))}
                className="inline-flex cursor-pointer items-center gap-1 rounded-full bg-[#f2f6f5] px-3 py-1.5 text-xs font-semibold hover:bg-[#baf3e9]"
              >
                {name} <span aria-hidden="true">×</span>
              </button>
            </li>
          ))}
        </ul>
      )}
      <select
        id="task-skill-picker"
        value=""
        onChange={(event) => {
          const id = Number(event.target.value)
          if (!full && available.some((skill) => skill.id === id)) onChange([...selectedIds, id])
        }}
        disabled={full || available.length === 0}
        aria-describedby="task-skills-help"
        className="mt-2 block h-11 w-full rounded-xl border border-[#d7e2de] bg-white px-3.5 text-sm focus-visible:outline-2 focus-visible:outline-[#239f76] disabled:opacity-60"
      >
        <option value="" disabled>{available.length ? 'Add a skill' : 'No other skills available'}</option>
        {available.map(({ id, name, category }) => <option key={id} value={id}>{name} · {category}</option>)}
      </select>
      <p id="task-skills-help" className="mt-2 text-xs text-[#526d65]">
        {full ? 'Remove a skill to add another.' : 'Add up to five skills from the worker skill catalog.'}
      </p>
    </div>
  )
}
