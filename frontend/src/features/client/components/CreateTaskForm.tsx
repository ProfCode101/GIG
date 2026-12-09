import { useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { TextField } from '../../../shared/components/TextField'
import type { CreateTaskRequest, TaskDurationUnit, TaskOptions } from '../types'
import { TaskLocationFields } from './TaskLocationFields'
import { TaskPostingSummary } from './TaskPostingSummary'

const panelStyle = 'space-y-5 rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6'
const inputStyle = 'mt-2 block w-full rounded-xl border border-[#d7e2de] bg-white px-3.5 text-sm font-normal focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]'

type CreateTaskFormProps = TaskOptions & {
  busy: boolean
  feedback?: ReactNode
  onSubmit: (request: CreateTaskRequest) => void
}

export function CreateTaskForm({ categories, areas, busy, feedback, onSubmit }: CreateTaskFormProps) {
  const [title, setTitle] = useState('')
  const [deadline, setDeadline] = useState('')
  const [budget, setBudget] = useState('')
  const [isRemote, setIsRemote] = useState(true)
  const [error, setError] = useState('')
  const categoryNames = new Map(categories.map(({ id, name_en }) => [id, name_en]))

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const fields = new FormData(event.currentTarget)
    const jobTitle = title.trim()
    const description = String(fields.get('description') ?? '').trim()
    const applicationDeadline = new Date(deadline)

    if (!jobTitle || !description) {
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
      description,
      category_id: Number(fields.get('category_id')),
      budget_tk: Number(budget),
      duration_value: Number(fields.get('duration_value')),
      duration_unit: fields.get('duration_unit') as TaskDurationUnit,
      deadline_at: applicationDeadline.toISOString(),
      is_remote: isRemote,
      area_id: isRemote ? null : Number(fields.get('area_id')),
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
            <select className={`h-[50px] ${inputStyle}`} name="category_id" defaultValue="" required>
              <option value="" disabled>Choose a category</option>
              {categories.map((category) => {
                const parent = category.parent_id === null ? undefined : categoryNames.get(category.parent_id)
                return <option key={category.id} value={category.id}>{parent ? `${parent} › ${category.name_en}` : category.name_en}</option>
              })}
            </select>
          </label>
          <label className="block text-sm font-semibold">
            Project description
            <textarea className={`min-h-32 resize-y py-3 ${inputStyle}`} name="description" placeholder="Describe the work and what you expect to receive." rows={4} maxLength={5000} required />
          </label>
          <TaskLocationFields areas={areas} isRemote={isRemote} onLocationChange={setIsRemote} />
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
              <TextField id="task-duration" name="duration_value" label="Duration" type="number" min={1} max={2147483647} step={1} placeholder="e.g. 5" required />
              <label className="block text-sm font-semibold">
                Unit
                <select name="duration_unit" className={`h-[50px] ${inputStyle}`} defaultValue="days">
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
