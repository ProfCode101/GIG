export type NationalIdDraft = {
  country: string
  name: string
  front: File | null
  back: File | null
}

export type VerificationStatus = 'pending' | 'verified'

export type SendCodeResult =
  | { status: 'sent'; expiresInSeconds: number; resendAfterSeconds: number }
  | { status: 'rate_limited'; message: string; retryAfterSeconds: number | null }
  | { status: 'error'; message: string }

export type VerifyEmailResult =
  | { status: 'verified' }
  | { status: 'invalid'; attemptsLeft: number | null }
  | { status: 'expired' }
  | { status: 'too_many_attempts' }
  | { status: 'error'; message: string }
