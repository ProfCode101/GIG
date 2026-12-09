import { Link } from 'react-router'
import { Button } from '../../../shared/components/Button'
import { CreateTaskForm } from '../components/CreateTaskForm'
import { useCreateTask, useTaskSetup } from '../hooks'

function SignInLink() {
  return <Link to="/auth" state={{ returnTo: '/client/tasks/new' }} className="font-semibold text-[#12684f] underline underline-offset-4">Sign in</Link>
}

export function CreateTaskPage() {
  const { state, retry } = useTaskSetup()
  const { post, submit, reset } = useCreateTask()

  const showForm = state.status === 'ready' && post.status !== 'created'

  return (
    <section className={showForm ? '' : 'mx-auto max-w-[720px] rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-8 lg:p-10'}>
      {showForm && <p className="mb-3 text-[11px] font-semibold uppercase text-[#526d65]">Client workspace / New project</p>}
      <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
        {post.status === 'created' ? 'Task created' : showForm ? 'Let’s bring your idea to life.' : 'Post a job'}
      </h1>

      {state.status === 'loading' && <p role="status" className="mt-3 text-sm text-[#526d65]">Loading task options…</p>}
      {state.status === 'signed_out' && (
        <p className="mt-3 text-sm text-[#526d65]"><SignInLink /> with a client account to create a task.</p>
      )}
      {state.status === 'client_required' && (
        <p className="mt-3 text-sm text-[#526d65]">Only client accounts can post a gig. <SignInLink /> with a client account to continue.</p>
      )}
      {state.status === 'error' && (
        <>
          <p role="alert" className="mt-3 text-sm text-red-700">{state.message}</p>
          <Button variant="secondary" className="mt-4" onClick={retry}>Try again</Button>
        </>
      )}

      {state.status === 'ready' && (post.status === 'created' ? (
        <div className="mt-5">
          <p role="status" className="rounded-xl bg-[#e6f6f1] p-4 text-sm">
            <strong>{post.task.title}</strong> was created with a budget of ৳{post.task.budget_tk.toLocaleString('en-BD')}.
            {' '}Status: <span className="capitalize">{post.task.status}</span>.
          </p>
          <Button className="mt-5" onClick={reset}>Create another task</Button>
        </div>
      ) : (
        <>
          <p className="mt-3 text-[15px] text-[#526d65]">A clear brief is the beginning of great work. Set your budget and choose when applications close.</p>
          {state.options.categories.length === 0 && <p role="status" className="mt-4 text-sm text-[#526d65]">No active categories are available yet.</p>}
          <CreateTaskForm
            {...state.options}
            busy={post.status === 'submitting'}
            onSubmit={submit}
            feedback={post.status === 'error' && (
              <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm text-red-800">
                {post.message} {post.signIn && <SignInLink />}
              </p>
            )}
          />
        </>
      ))}
    </section>
  )
}
