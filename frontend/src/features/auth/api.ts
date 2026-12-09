import type {
  Account,
  LoginResponse,
  MessageResponse,
  RegisterRequest,
  RequestResetResult,
  VerifyResetCodeResult,
} from './types'
import {
  clearAccessToken as clearStoredAccessToken,
  getAccessToken as readAccessToken,
  setAccessToken,
} from '../../shared/api/authToken'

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

export function sendPhoneOtp(phone: string): Promise<MessageResponse> {
  return postJson('/auth/phone/send-otp', { phone })
}

export function verifyPhoneOtp(phone: string, code: string): Promise<Account> {
  return postJson('/auth/phone/verify-otp', { phone, code })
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

export function getAccessToken(): string | null {
  return readAccessToken()
}

export async function getCurrentAccount(token: string): Promise<Account> {
  const response = await fetch(`${API_BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  })
  const body: unknown = await response.json()
  if (!response.ok) throw new Error(errorMessage(body, response.status))
  return body as Account
}



export const demoResetAccount = 'alex.morgan@gig.test'
export const demoResetCode = '482290'
export const demoExpiredCode = '000000'

const codeLifetimeSeconds = 5 * 60

export const maxCodeAttempts = 5

// Wrong attempts per email for the code that is currently active.
const wrongAttempts = new Map<string, number>()

function simulateLatency() {
  return new Promise((resolve) => window.setTimeout(resolve, 600))
}

export async function requestPasswordReset(email: string): Promise<RequestResetResult> {
  await simulateLatency()

  if (email.trim().toLowerCase() !== demoResetAccount) {
    return { status: 'not_found' }
  }

  wrongAttempts.delete(email.trim().toLowerCase()) // a new code starts with fresh attempts
  return { status: 'sent', expiresInSeconds: codeLifetimeSeconds }
}

export async function verifyResetCode(email: string, code: string): Promise<VerifyResetCodeResult> {
  await simulateLatency()
  const key = email.trim().toLowerCase()
  const used = wrongAttempts.get(key) ?? 0

  if (used >= maxCodeAttempts) return { status: 'too_many_attempts' }
  if (code === demoExpiredCode) return { status: 'expired' }

  if (code !== demoResetCode) {
    wrongAttempts.set(key, used + 1)
    const attemptsLeft = maxCodeAttempts - used - 1
    return attemptsLeft > 0 ? { status: 'invalid', attemptsLeft } : { status: 'too_many_attempts' }
  }

  wrongAttempts.delete(key)
  return { status: 'verified', resetToken: crypto.randomUUID() }
}

export async function resetPassword(_resetToken: string, _newPassword: string): Promise<void> {
  await simulateLatency()
}
