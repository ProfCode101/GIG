import { useState } from 'react'
import { Link } from 'react-router'
import { TaskCard } from '../components/TaskCard'
import { TaskDetailModal } from '../components/TaskDetailModal'
import { TaskFilters } from '../components/TaskFilters'
import { useTaskBrowser } from '../hooks'

const buttonClass =
  'inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] bg-white px-4 text-sm font-semibold hover:bg-[#e6f6f1] disabled:cursor-not-allowed disabled:opacity-50'

function AccessMessage({ error }: { error: string }) {
  const isSignIn = error.includes('Please sign in')
  const needsWorkerAccount = error.includes('Only workers')
  return (
    <div role="alert" className="rounded-2xl border border-[#d7e2de] bg-white p-6 sm:p-8">
      <h2 className="text-xl font-semibold">{isSignIn ? 'Sign in to find work' : needsWorkerAccount ? 'Worker account required' : 'Worker verification required'}</h2>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#526d65]">{error}</p>
      <div className="mt-5 flex flex-wrap gap-3">
        <Link to={isSignIn || needsWorkerAccount ? '/auth' : '/verification'} className="inline-flex min-h-11 items-center rounded-xl bg-[#2bad80] px-5 text-sm font-semibold text-[#032f26] hover:bg-[#239f76]">
          {isSignIn ? 'Sign in' : needsWorkerAccount ? 'Switch accounts' : 'Continue verification'}
        </Link>
        {isSignIn && <Link to="/auth/register" className={buttonClass}>Create an account</Link>}
      </div>
    </div>
  )
}

export function BrowseTasksPage() {
  const taskBrowser = useTaskBrowser()
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null)
  const accessBlocked = /Please sign in|identity must be verified|Only workers/i.test(taskBrowser.error)
  const currentPage = Math.floor(taskBrowser.offset / taskBrowser.pageSize) + 1

  return (
    <section aria-labelledby="tasks-title">
      <div className="flex flex-col justify-between gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-end">
        <div>
          <span className="inline-flex rounded-full bg-[#baf3e9] px-3 py-1.5 text-xs font-semibold uppercase tracking-wide text-[#063830]">Worker workspace</span>
          <h1 id="tasks-title" className="mt-4 text-3xl font-semibold tracking-tight sm:text-4xl">Find your next task</h1>
          <p className="mt-3 max-w-2xl text-sm leading-relaxed text-[#526d65]">Explore open work and send clients an offer that fits the task.</p>
        </div>
        <Link to="/offers" className={buttonClass}>My offers</Link>
      </div>

      <div className="mt-6">
        {accessBlocked ? (
          <AccessMessage error={taskBrowser.error} />
        ) : (
          <>
            <TaskFilters
              filters={taskBrowser.filters}
              onChange={taskBrowser.setFilters}
              onSubmit={(event) => {
                event.preventDefault()
                taskBrowser.applyFilters()
              }}
              disabled={taskBrowser.loading}
            />
            {taskBrowser.error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{taskBrowser.error}</p>}
            <div className="mt-7 flex items-center justify-between gap-4">
              <p className="text-sm text-[#526d65]">
                {taskBrowser.loading ? 'Searching open tasks…' : `${taskBrowser.tasks.total} open ${taskBrowser.tasks.total === 1 ? 'task' : 'tasks'}`}
              </p>
              <button type="button" onClick={taskBrowser.refresh} disabled={taskBrowser.loading} className="text-sm font-semibold text-[#12684f] hover:underline disabled:opacity-50">Refresh results</button>
            </div>
            {taskBrowser.loading ? (
              <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading available tasks…</div>
            ) : taskBrowser.tasks.items.length ? (
              <>
                <div className="mt-4 grid gap-4 lg:grid-cols-2">
                  {taskBrowser.tasks.items.map((task) => <TaskCard key={task.id} task={task} onOpen={setSelectedTaskId} />)}
                </div>
                <div className="mt-6 flex items-center justify-between gap-4">
                  <button type="button" className={buttonClass} disabled={taskBrowser.offset === 0 || taskBrowser.loading} onClick={() => taskBrowser.setOffset(Math.max(0, taskBrowser.offset - taskBrowser.pageSize))}>Previous</button>
                  <span className="text-sm text-[#526d65]">Page {currentPage}</span>
                  <button type="button" className={buttonClass} disabled={taskBrowser.offset + taskBrowser.pageSize >= taskBrowser.tasks.total || taskBrowser.loading} onClick={() => taskBrowser.setOffset(taskBrowser.offset + taskBrowser.pageSize)}>Next</button>
                </div>
              </>
            ) : (
              <div className="mt-5 rounded-2xl border border-dashed border-[#b8d5ca] bg-white p-10 text-center">
                <h2 className="text-lg font-semibold">No tasks match those filters</h2>
                <p className="mt-2 text-sm text-[#526d65]">Try widening your budget or location filters, or clear them to see all open work.</p>
              </div>
            )}
          </>
        )}
      </div>

      {selectedTaskId && (
        <TaskDetailModal
          jobId={selectedTaskId}
          onClose={() => setSelectedTaskId(null)}
          onApplied={taskBrowser.refresh}
        />
      )}
    </section>
  )
}
