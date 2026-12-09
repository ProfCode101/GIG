export type PasswordResetState = {
  email: string
  /** Epoch milliseconds when the emailed code stops working. */
  codeExpiresAt: number | null
  /** Epoch milliseconds when another code may be requested. */
  resendAvailableAt: number | null
  resetToken: string | null
}

export type UserRole = 'client' | 'worker'

export type Account = {
  id: string
  full_name: string
  email: string | null
  phone: string | null
  status: string
  phone_verified_at: string | null
  email_verified_at: string | null
  roles: UserRole[]
}

export type RegisterRequest = {
  full_name: string
  email: string
  phone: string
  password: string
  role: UserRole
}

export type LoginResponse = {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  account: Account
}

export type MessageResponse = {
  message: string
}

export type PasswordResetFlow = {
  reset: PasswordResetState
  updateReset: (change: Partial<PasswordResetState>) => void
}

export type RequestResetResult =
  | { status: 'sent'; expiresInSeconds: number; resendAfterSeconds: number }
  | { status: 'not_found' }
  | { status: 'rate_limited'; message: string }
  | { status: 'error'; message: string }

export type VerifyResetCodeResult =
  | { status: 'verified'; resetToken: string }
  | { status: 'invalid'; attemptsLeft: number | null }
  | { status: 'too_many_attempts' }
  | { status: 'expired' }
  | { status: 'error'; message: string }

export type ResetPasswordResult = { status: 'done' } | { status: 'invalid_token'; message: string } | { status: 'error'; message: string }

export type SendCodeResult =
  | { status: 'sent'; expiresInSeconds: number; resendAfterSeconds: number }
  | { status: 'rate_limited'; message: string; retryAfterSeconds: number | null }
  | { status: 'error'; message: string }

export type VerifyEmailResult =
  | { status: 'verified'; account: Account }
  | { status: 'invalid'; attemptsLeft: number | null }
  | { status: 'expired' }
  | { status: 'too_many_attempts' }
  | { status: 'error'; message: string }

export type EmailVerificationRouteState = {
  email: string
  resendAvailableAt?: number
  codeSent?: boolean
  sendError?: string
}

export type AccountSession =
  | { status: 'signed_out' | 'loading' | 'error' }
  | { status: 'authenticated'; account: Account }
