import { Link } from 'react-router'

export function HomePage() {
  return (
    <>
      <h1 className="text-4xl font-semibold tracking-tight">Welcome to Gig Platform</h1>
      <p className="mt-3 text-[#526d65]">Explore the authentication and tasks demos.</p>
      <div className="mt-6 flex flex-wrap gap-3">
        <Link className="rounded-xl bg-[#2bad80] px-4 py-2 font-semibold text-[#032f26] hover:bg-[#39c094]" to="/tasks">
          Browse tasks
        </Link>
        <Link className="rounded-xl border border-[#d7e2de] bg-white px-4 py-2 font-medium hover:bg-[#e6f6f1]" to="/auth">
          View auth demo
        </Link>
      </div>
    </>
  )
}
