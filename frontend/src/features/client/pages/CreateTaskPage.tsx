import { Link } from 'react-router'
import { Button } from '../../../shared/components/Button'
import { CreateTaskForm } from '../components/CreateTaskForm'
import { useCreateTask, useTaskSetup } from '../hooks'

function SignInLink() {
  return <Link to="/auth" state={{ returnTo: '/tasks/new' }} className="font-semibold text-[#12684f] underline underline-offset-4">Sign in</Link>
}

export function CreateTaskPage() {
  const { state, retry } = useTaskSetup()
  const { post, submit, retryCheckout } = useCreateTask()

  if (post.status === 'checkout_error') {
    return <section className="mx-auto max-w-xl rounded-2xl border border-[#d7e2de] bg-white p-6">
      <h1 className="text-2xl font-semibold">Your job is saved</h1>
      <p className="mt-3 text-sm text-[#526d65]">We couldn’t open shurjoPay checkout. Continue payment for this job below.</p>
      <p role="alert" className="mt-3 text-sm text-red-700">{post.message}</p>
      <Button className="mt-5" onClick={retryCheckout}>Retry checkout</Button>
      <Link to={`/payments/jobs/${post.task.id}`} className="mt-4 block text-sm font-semibold text-[#12684f] underline">Check payment status</Link>
    </section>
  }

  const showForm = state.status === 'ready'

  return (
    <section className={showForm ? '' : 'mx-auto max-w-[720px] rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-8 lg:p-10'}>
      {showForm && <p className="mb-3 text-[11px] font-semibold uppercase text-[#526d65]">Client workspace / New project</p>}
      <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">
        Lets Get it Done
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

      {state.status === 'ready' && (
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
      )}
    </section>
  )
}
