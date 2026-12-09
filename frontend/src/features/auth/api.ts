import type {
  Account,
  LoginResponse,
  RegisterRequest,
  RequestResetResult,
  ResetPasswordResult,
  SendCodeResult,
  VerifyEmailResult,
  VerifyResetCodeResult,
} from './types'
import {
  clearAccessToken as clearStoredAccessToken,
  setAccessToken,
} from '../../shared/api/authToken'
import { ApiError, apiPost, errorMessage as apiErrorMessage } from '../../shared/api/apiClient'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') ?? '/api'

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function errorMessage(body: unknown, status: number): string {
  if (isRecord(body) && typeof body.detail === 'string') return body.detail
  if (isRecord(body) && Array.isArray(body.detail)) {
    const firstError = body.detail.find(
      (item): item is Record<string, unknown> => isRecord(item) && typeof item.msg === 'string',
    )
    if (firstError && typeof firstError.msg === 'string') return firstError.msg
  }
  return `Request failed (${status})`
}

async function postJson<T>(path: string, payload: unknown): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  const body: unknown = await response.json()
  if (!response.ok) throw new Error(errorMessage(body, response.status))
  return body as T
}

export function registerAccount(payload: RegisterRequest): Promise<Account> {
  return postJson('/auth/register', payload)
}

export function login(email: string, password: string): Promise<LoginResponse> {
  return postJson('/auth/login', { email, password })
}

export function saveAccessToken(token: string): void {
  setAccessToken(token)
}

export function clearAccessToken(): void {
  clearStoredAccessToken()
}

export async function getCurrentAccount(token: string, signal?: AbortSignal): Promise<Account> {
  const response = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
    signal,
    cache: 'no-store',
  })
  const body: unknown = await response.json()
  if (!response.ok) throw new ApiError(response.status, errorMessage(body, response.status))
  return body as Account
}

/** Matches the backend's `otp_max_attempts` setting: wrong tries allowed per code. */
export const maxCodeAttempts = 5

type OtpSentResponse = { message: string; expires_in: number; resend_after: number }
type ResetTokenResponse = { reset_token: string; expires_in: number }

export async function requestPasswordReset(email: string): Promise<RequestResetResult> {
  try {
    const reply = await apiPost<OtpSentResponse>('/auth/password/email/forgot', { email })
    return { status: 'sent', expiresInSeconds: reply.expires_in, resendAfterSeconds: reply.resend_after }
  } catch (error) {
    if (error instanceof ApiError && error.code === 'account_not_found') return { status: 'not_found' }
    if (error instanceof ApiError && error.status === 429) {
      return { status: 'rate_limited', message: error.message }
    }
    return { status: 'error', message: apiErrorMessage(error) }
  }
}

export async function verifyResetCode(email: string, code: string): Promise<VerifyResetCodeResult> {
  try {
    const reply = await apiPost<ResetTokenResponse>('/auth/password/email/verify-otp', { email, code })
    return { status: 'verified', resetToken: reply.reset_token }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.code === 'otp_expired') return { status: 'expired' }
      if (error.code === 'otp_too_many_attempts') return { status: 'too_many_attempts' }
      if (error.code === 'otp_invalid') return { status: 'invalid', attemptsLeft: error.attemptsLeft ?? null }
    }
    return { status: 'error', message: apiErrorMessage(error) }
  }
}

export async function resetPassword(resetToken: string, newPassword: string): Promise<ResetPasswordResult> {
  try {
    await apiPost('/auth/password/reset', { reset_token: resetToken, new_password: newPassword })
    return { status: 'done' }
  } catch (error) {
    if (error instanceof ApiError && error.status === 400) {
      return { status: 'invalid_token', message: error.message }
    }
    return { status: 'error', message: apiErrorMessage(error) }
  }
}

export async function sendEmailVerificationCode(email: string): Promise<SendCodeResult> {
  try {
    const reply = await apiPost<OtpSentResponse>('/auth/email/send-otp', { email })
    return { status: 'sent', expiresInSeconds: reply.expires_in, resendAfterSeconds: reply.resend_after }
  } catch (error) {
    if (error instanceof ApiError && error.status === 429) {
      return { status: 'rate_limited', message: error.message, retryAfterSeconds: error.retryAfterSeconds ?? null }
    }
    return { status: 'error', message: apiErrorMessage(error) }
  }
}

export async function verifyEmailCode(email: string, code: string): Promise<VerifyEmailResult> {
  try {
    const account = await apiPost<Account>('/auth/email/verify-otp', { email, code })
    return { status: 'verified', account }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.code === 'otp_expired') return { status: 'expired' }
      if (error.code === 'otp_too_many_attempts') return { status: 'too_many_attempts' }
      if (error.code === 'otp_invalid') return { status: 'invalid', attemptsLeft: error.attemptsLeft ?? null }
    }
    return { status: 'error', message: apiErrorMessage(error) }
  }
}
