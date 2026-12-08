export type PasswordResetState = {
  email: string
  /** Epoch milliseconds when the emailed code stops working. */
  codeExpiresAt: number | null
  resetToken: string | null
}

export type PasswordResetFlow = {
  reset: PasswordResetState
  updateReset: (change: Partial<PasswordResetState>) => void
}

export type RequestResetResult =
  | { status: 'sent'; expiresInSeconds: number }
  | { status: 'not_found' }

export type VerifyResetCodeResult =
  | { status: 'verified'; resetToken: string }
  | { status: 'invalid'; attemptsLeft: number }
  | { status: 'too_many_attempts' }
  | { status: 'expired' }
