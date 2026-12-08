export type PasswordResetState = {
  email: string
  /** Epoch milliseconds when the emailed code stops working. */
  codeExpiresAt: number | null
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
  | { status: 'sent'; expiresInSeconds: number }
  | { status: 'not_found' }

export type VerifyResetCodeResult =
  | { status: 'verified'; resetToken: string }
  | { status: 'invalid'; attemptsLeft: number }
  | { status: 'too_many_attempts' }
  | { status: 'expired' }

export type PasswordStrength = {
  /** 0 when empty, otherwise 1 (weak) to 4 (strong). */
  score: 0 | 1 | 2 | 3 | 4
  label: string
}
