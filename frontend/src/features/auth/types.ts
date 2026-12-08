export type PasswordResetState = {
  email: string
  /** Epoch milliseconds when the emailed code stops working. */
  codeExpiresAt: number | null
  /** Epoch milliseconds when another code may be requested. */
  resendAvailableAt: number | null
  resetToken: string | null
}

export type PasswordResetFlow = {
  reset: PasswordResetState
  updateReset: (change: Partial<PasswordResetState>) => void
}

/** The backend answers the same way whether or not the email has an account. */
export type RequestResetResult =
  | { status: 'sent'; expiresInSeconds: number; resendAfterSeconds: number }
  | { status: 'rate_limited'; message: string }
  | { status: 'error'; message: string }

export type VerifyResetCodeResult =
  | { status: 'verified'; resetToken: string }
  | { status: 'invalid'; attemptsLeft: number | null }
  | { status: 'too_many_attempts' }
  | { status: 'expired' }
  | { status: 'error'; message: string }

export type ResetPasswordResult = { status: 'done' } | { status: 'invalid_token'; message: string } | { status: 'error'; message: string }
