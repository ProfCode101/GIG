import type { PasswordStrength } from './types'

export const minPasswordLength = 8

const labels = ['', 'Weak', 'Fair', 'Good', 'Strong'] as const

export function getPasswordStrength(password: string): PasswordStrength {
  if (!password) return { score: 0, label: '' }

  const variety = [/[a-z]/, /[A-Z]/, /[0-9]/, /[^A-Za-z0-9]/].filter((pattern) => pattern.test(password)).length

  let score = 1
  if (password.length >= minPasswordLength && variety >= 2) score = 2
  if (password.length >= minPasswordLength && variety >= 3) score = 3
  if (password.length >= 12 && variety >= 3) score = 4

  const clamped = score as PasswordStrength['score']
  return { score: clamped, label: `${labels[clamped]} · ${password.length} characters` }
}
