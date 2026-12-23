import { Outlet } from 'react-router'
import { Footer } from './Footer'
import { Header } from './Header'
import { ScrollToTop } from './ScrollToTop'

type MainLayoutProps = {
  /** Let pages render edge-to-edge sections instead of the padded content column. */
  fullWidth?: boolean
}

export function MainLayout({ fullWidth = false }: MainLayoutProps) {
  return (
    <div className="flex min-h-dvh flex-col bg-[#f2f6f5] text-[#063830]">
      <ScrollToTop />
      <Header />
      <main
        className={
          fullWidth
            ? 'flex-1'
            : 'mx-auto w-full max-w-[1440px] flex-1 px-5 pt-10 pb-16 sm:px-10 lg:pt-12 xl:px-20'
        }
      >
        <Outlet />
      </main>
      <Footer />
    </div>
  )
}
