// Small formatting helpers (no server calls), shared by the profile components.

/** "Mar 2025" */
export function monthYear(value: string | null) {
  if (!value) return ''
  return new Date(value).toLocaleDateString('en-GB', { month: 'short', year: 'numeric' })
}

/** "5 Mar 2025" */
export function shortDate(value: string) {
  return new Date(value).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' })
}

/** "Rahim Uddin" -> "RU", shown in the round avatar of a review. */
export function initials(name: string) {
  return name.split(/\s+/).slice(0, 2).map((part) => part.charAt(0).toUpperCase()).join('')
}

/** 1500 -> "৳ 1,500" */
export const taka = (amount: number) => `৳ ${amount.toLocaleString('en-BD')}`

/** The link to someone's profile, e.g. /profiles/abc?role=client */
export function publicProfilePath(userId: string, role?: 'worker' | 'client') {
  return `/profiles/${userId}${role ? `?role=${role}` : ''}`
}
