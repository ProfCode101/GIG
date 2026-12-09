import { useEffect, useState } from 'react'
import { useOutletContext } from 'react-router'
import type { PasswordResetFlow } from './types'

export function usePasswordResetFlow() {
  return useOutletContext<PasswordResetFlow>()
}

/** Time left until `deadline` (epoch ms), ticking once a second. */
export function useCountdown(deadline: number | null) {
  const [now, setNow] = useState(() => Date.now())

  useEffect(() => {
    if (!deadline) return

    const timer = window.setInterval(() => setNow(Date.now()), 1000)
    return () => window.clearInterval(timer)
  }, [deadline])

  const secondsLeft = deadline ? Math.max(0, Math.ceil((deadline - now) / 1000)) : 0

  const minutes = String(Math.floor(secondsLeft / 60)).padStart(2, '0')
  const seconds = String(secondsLeft % 60).padStart(2, '0')

  return { secondsLeft, display: `${minutes}:${seconds}` }
}
