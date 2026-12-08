import { Outlet } from 'react-router'
import { Header } from './Header'

export function MainLayout() {
  return (
    <div className="flex min-h-dvh flex-col bg-[#f2f6f5] text-[#063830]">
      <Header />
      <main className="mx-auto w-full max-w-[1440px] flex-1 px-5 pt-10 pb-16 sm:px-10 lg:pt-12 xl:px-20">
        <Outlet />
      </main>
      <footer className="mx-auto w-full max-w-[1440px] px-5 py-6 text-xs text-[#526d65] sm:px-10 xl:px-20">
        © 2026 GIG
      </footer>
    </div>
  )
}
