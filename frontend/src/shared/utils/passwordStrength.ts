export type PasswordStrength = {
  /** 0 when empty, otherwise 1 (weak) to 4 (strong). */
  score: 0 | 1 | 2 | 3 | 4
  label: string
}

export const minPasswordLength = 8
const maxPasswordBytes = 72

/** The backend's password rule: 8+ characters and at most 72 UTF-8 bytes. Returns '' when valid. */
export function validateNewPassword(password: string) {
  if (password.length < minPasswordLength) return `Use at least ${minPasswordLength} characters.`
  if (new TextEncoder().encode(password).length > maxPasswordBytes) return 'That password is too long. Try a shorter one.'
  return ''
}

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
