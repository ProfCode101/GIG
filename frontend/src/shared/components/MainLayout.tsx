import { Outlet } from 'react-router'
import { Header } from './Header'

export function MainLayout() {
  return (
    <div className="flex min-h-dvh flex-col bg-slate-50 text-slate-900">
      <Header />
      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-12">
        <Outlet />
      </main>
      <footer className="border-t border-slate-200 bg-white">
        <div className="mx-auto max-w-5xl px-6 py-4 text-sm text-slate-600">
          Gig Platform
        </div>
      </footer>
    </div>
  )
}
