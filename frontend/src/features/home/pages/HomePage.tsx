import { Link } from 'react-router'

export function HomePage() {
  return (
    <>
      <h1 className="text-4xl font-semibold tracking-tight">Welcome to Gig Platform</h1>
      <p className="mt-3 text-slate-600">Explore the authentication and tasks demos.</p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link className="rounded-md bg-blue-700 px-4 py-2 font-medium text-white hover:bg-blue-800" to="/tasks">
          Browse tasks
        </Link>
        <Link className="rounded-md border border-slate-300 bg-white px-4 py-2 font-medium hover:bg-slate-100" to="/auth">
          View auth demo
        </Link>
      </div>
    </>
  )
}
