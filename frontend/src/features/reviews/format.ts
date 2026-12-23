import type { ReviewRole } from './types'

/** "Alex Morgan" becomes "Alex". Uses the fallback when there is no name. */
export function firstName(fullName: string | null | undefined, fallback: string): string {
  const first = fullName?.trim().split(/\s+/)[0]
  return first || fallback
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short', year: 'numeric' })
}

/** "great_communication" becomes "Great communication". */
export function humanizeTag(code: string): string {
  const words = code.replace(/[_-]+/g, ' ').trim()
  return words.charAt(0).toUpperCase() + words.slice(1)
}

/** What the other person is called on this task. */
export function counterpartRoleLabel(myRole: ReviewRole): string {
  return myRole === 'client' ? 'Freelancer' : 'Client'
}
