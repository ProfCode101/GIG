import { useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../../shared/components/Button'
import { errorMessage } from '../../../shared/api/apiClient'
import { maxSkillsPerWorker, updateWorkerSkills } from '../api'
import type { Profile, Skill } from '../types'
import { SaveStatus } from './SaveStatus'
import { SkillPicker } from './SkillPicker'

type SkillsFormProps = {
  profile: Profile
  catalog: Skill[]
  onSaved: (profile: Profile) => void
}

function sameSkills(a: number[], b: number[]) {
  return a.length === b.length && a.every((id) => b.includes(id))
}

export function SkillsForm({ profile, catalog, onSaved }: SkillsFormProps) {
  const [selected, setSelected] = useState<number[]>(profile.skillIds)
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState({ message: '', tone: 'success' as 'success' | 'error' })
  const dirty = !sameSkills(selected, profile.skillIds)
  const selectedSkills = selected
    .map((id) => catalog.find((skill) => skill.id === id))
    .filter((skill): skill is Skill => Boolean(skill))

  function toggle(id: number) {
    setStatus({ message: '', tone: 'success' })
    setSelected((current) => (current.includes(id) ? current.filter((skillId) => skillId !== id) : [...current, id]))
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSaving(true)
    try {
      onSaved(await updateWorkerSkills(selected))
      setStatus({ message: 'Skills saved.', tone: 'success' })
    } catch (error) {
      setStatus({ message: `We couldn’t save your skills. ${errorMessage(error)}`, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h3 className="text-sm font-semibold">Your skills</h3>
        <p className="text-xs text-[#526d65] tabular-nums">
          {selected.length} of {maxSkillsPerWorker} selected
        </p>
      </div>

      {selectedSkills.length > 0 ? (
        <ul aria-label="Selected skills" className="mt-3 flex flex-wrap gap-2">
          {selectedSkills.map((skill) => (
            <li key={skill.id}>
              <button
                type="button"
                onClick={() => toggle(skill.id)}
                aria-label={`Remove ${skill.name}`}
                className="inline-flex cursor-pointer items-center gap-2 rounded-full bg-[#baf3e9] py-1.5 pr-2.5 pl-3.5 text-sm font-medium hover:bg-[#a5ebdf]"
              >
                {skill.name}
                <span aria-hidden="true" className="text-base leading-none">×</span>
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-3 rounded-xl bg-[#fdf2d7] p-3 text-sm text-[#754c0e]">
          Add at least one skill so clients can find you.
        </p>
      )}

      <SkillPicker catalog={catalog} selected={selected} full={selected.length >= maxSkillsPerWorker} onToggle={toggle} />

      <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-[#d7e2de] pt-6">
        <Button type="submit" disabled={!dirty || saving}>
          {saving ? 'Saving…' : 'Save skills'}
        </Button>
        {dirty && !saving && (
          <Button variant="secondary" onClick={() => setSelected(profile.skillIds)}>
            Discard
          </Button>
        )}
        <SaveStatus message={status.message} tone={status.tone} />
      </div>
    </form>
  )
}
