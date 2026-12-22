export function monthYear(value: string | null) {
  if (!value) return ''
  return new Date(value).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })
}

export function shortDate(value: string) {
  return new Date(value).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

export function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((part) => part.charAt(0).toUpperCase()).join('')
}

export const taka = (amount: number) => `৳ ${amount.toLocaleString('en-BD')}`

export function publicProfilePath(userId: string, role?: 'worker' | 'client') {
  return `/profiles/${userId}${role ? `?role=${role}` : ''}`
}
