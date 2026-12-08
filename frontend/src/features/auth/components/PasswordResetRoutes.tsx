import { useState } from 'react'
import { Outlet } from 'react-router'
import type { PasswordResetFlow, PasswordResetState } from '../types'

/** Keeps the reset email, code expiry and reset token while the user moves between steps. */
export function PasswordResetRoutes() {
  const [reset, setReset] = useState<PasswordResetState>({
    email: '',
    codeExpiresAt: null,
    resendAvailableAt: null,
    resetToken: null,
  })

  function updateReset(change: Partial<PasswordResetState>) {
    setReset((current) => ({ ...current, ...change }))
  }

  return <Outlet context={{ reset, updateReset } satisfies PasswordResetFlow} />
}
