import { useEffect, useState } from 'react'
import { getUnreadCount } from './api'

const refreshEveryMs = 60_000

/** The unread number for the bell. It refreshes once a minute. */
export function useUnreadCount() {
  const [count, setCount] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    function refresh() {
      getUnreadCount(controller.signal)
        .then((result) => setCount(result.unread_count))
        .catch(() => {
          // If the check fails, the bell simply keeps its old number.
        })
    }

    refresh()
    const timer = window.setInterval(refresh, refreshEveryMs)
    return () => {
      controller.abort()
      window.clearInterval(timer)
    }
  }, [])

  return { count, setCount }
}
