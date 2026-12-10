import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { TextField } from '../../../shared/components/TextField'
import type { CreateTaskRequest, TaskDurationUnit, TaskOptions } from '../types'
import { TaskSkillFields } from './TaskSkillFields'
import { TaskLocationFields } from './TaskLocationFields'
import { TaskPostingSummary } from './TaskPostingSummary'

const panelStyle = 'space-y-5 rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6'
const inputStyle = 'mt-2 block w-full rounded-xl border border-[#d7e2de] bg-white px-3.5 text-sm font-normal focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]'

type CreateTaskFormProps = TaskOptions & {
  busy: boolean
  feedback?: ReactNode
  onSubmit: (request: CreateTaskRequest) => void
}

export function CreateTaskForm({ categories, areas, skills, busy, feedback, onSubmit }: CreateTaskFormProps) {
  const [title, setTitle] = useState('')
  const [skillIds, setSkillIds] = useState<number[]>([])
  const selectedSkills = skills.filter(({ id }) => skillIds.includes(id))
  const [description, setDescription] = useState('')
  const [categoryId, setCategoryId] = useState('')
  const [areaId, setAreaId] = useState('')
  const [duration, setDuration] = useState('')
  const [durationUnit, setDurationUnit] = useState<TaskDurationUnit>('days')
  const [deadline, setDeadline] = useState('')
  const [budget, setBudget] = useState('')
  const [isRemote, setIsRemote] = useState(true)
  const [error, setError] = useState('')
  const categoryNames = new Map(categories.map(({ id, name_en }) => [id, name_en]))
  const categoryOptions = categories.map(({ id, name_en, parent_id }) => {
    const parent = parent_id === null ? undefined : categoryNames.get(parent_id)
    return { id, label: parent ? `${parent} › ${name_en}` : name_en }
  })
  const selectedCategory = categoryOptions.find(({ id }) => String(id) === categoryId)
  const selectedArea = areas.find(({ id }) => String(id) === areaId)

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const jobTitle = title.trim()
    const jobDescription = description.trim()
    const applicationDeadline = new Date(deadline)

    if (!jobTitle || !jobDescription) {
      setError('Enter a task title and description.')
      return
    }
    if (!Number.isFinite(applicationDeadline.getTime()) || applicationDeadline <= new Date()) {
      setError('Choose an application deadline in the future.')
      return
    }

    setError('')
    onSubmit({
      title: jobTitle,
      description: jobDescription,
      category_id: Number(categoryId),
      budget_tk: Number(budget),
      duration_value: Number(duration),
      duration_unit: durationUnit,
      deadline_at: applicationDeadline.toISOString(),
      is_remote: isRemote,
      area_id: isRemote ? null : Number(areaId),
      skill_ids: skillIds,
    })
  }

  return (
    <form onSubmit={handleSubmit} className="mt-8 grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_300px] xl:grid-cols-[minmax(0,1fr)_352px] xl:gap-8">
      <fieldset disabled={busy} className="min-w-0 space-y-6">
        <section aria-labelledby="task-details-heading" className={panelStyle}>
          <h2 id="task-details-heading" className="text-xl font-semibold">The project</h2>
          <TextField id="task-title" name="title" label="Job title" placeholder="e.g. Brand identity for a coffee studio" hint="Be specific about the work you need." value={title} onChange={(event) => setTitle(event.target.value)} maxLength={150} required />
          <label className="block text-sm font-semibold">
            Category
            <select className={`h-[50px] ${inputStyle}`} name="category_id" value={categoryId} onChange={(event) => setCategoryId(event.target.value)} required>
              <option value="" disabled>Choose a category</option>
              {categoryOptions.map(({ id, label }) => <option key={id} value={id}>{label}</option>)}
            </select>
          </label>
          <label className="block text-sm font-semibold">
            Project description
            <textarea className={`min-h-32 resize-y py-3 ${inputStyle}`} name="description" value={description} onChange={(event) => setDescription(event.target.value)} placeholder="Describe the work and what you expect to receive." rows={4} maxLength={5000} required />
          </label>
          <TaskSkillFields skills={skills} selected={selectedSkills} onChange={setSkillIds} />
          <TaskLocationFields areas={areas} isRemote={isRemote} onLocationChange={setIsRemote} areaId={areaId} onAreaChange={setAreaId} />
        </section>

        <section aria-labelledby="task-budget-heading" className={panelStyle}>
          <h2 id="task-budget-heading" className="text-xl font-semibold">Timeline &amp; budget</h2>
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">
            <TextField
              id="task-deadline"
              name="deadline_at"
              label="Application deadline"
              type="datetime-local"
              value={deadline}
              onChange={(event) => setDeadline(event.target.value)}
              hint="Use your local time."
              required
            />
            <TextField
              id="task-budget"
              name="budget_tk"
              label="Fixed budget (৳)"
              type="number"
              min={100}
              step={1}
              value={budget}
              onChange={(event) => setBudget(event.target.value)}
              placeholder="100"
              hint="Minimum ৳100."
              required
            />
            <div className="grid grid-cols-2 gap-2 sm:col-span-2 xl:col-span-1">
              <TextField id="task-duration" name="duration_value" label="Duration" value={duration} onChange={(event) => setDuration(event.target.value)} type="number" min={1} max={2147483647} step={1} placeholder="e.g. 5" required />
              <label className="block text-sm font-semibold">
                Unit
                <select name="duration_unit" className={`h-[50px] ${inputStyle}`} value={durationUnit} onChange={(event) => setDurationUnit(event.target.value as TaskDurationUnit)}>
                  <option value="hours">Hours</option>
                  <option value="days">Days</option>
                  <option value="weeks">Weeks</option>
                  <option value="months">Months</option>
                </select>
              </label>
            </div>
          </div>
        </section>
      </fieldset>

      <TaskPostingSummary
        title={title}
        description={description}
        skills={selectedSkills}
        category={selectedCategory?.label}
        location={isRemote ? 'Remote' : selectedArea ? `On-site · ${selectedArea.name_en}` : 'On-site'}
        duration={duration ? `${duration} ${Number(duration) === 1 ? durationUnit.slice(0, -1) : durationUnit}` : undefined}
        deadline={deadline}
        budget={budget}
        busy={busy}
        canSubmit={categories.length > 0}
        feedback={(error || feedback) && (
          <>
            {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
            {feedback}
          </>
        )}
      />
    </form>
  )
}
