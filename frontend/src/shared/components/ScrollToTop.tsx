import { useEffect } from 'react'
import { useLocation } from 'react-router'

/** Start every newly opened page at the top, e.g. after following a footer link. */
export function ScrollToTop() {
  const { pathname } = useLocation()

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return null
}
