export const taka = (amount: number) => `৳ ${amount.toLocaleString('en-BD')}`

export const plural = (count: number, word: string) => `${count} ${word}${count === 1 ? '' : 's'}`

export function duration(value: number, unit: string) {
  const single = unit.endsWith('s') ? unit.slice(0, -1) : unit
  return `${value} ${value === 1 ? single : `${single}s`}`
}

/** "Jan 1" (this year) or "Jan 1, 2027" */
export function shortDate(iso: string, now = new Date()) {
  const at = new Date(iso)
  return at.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    ...(at.getFullYear() === now.getFullYear() ? {} : { year: 'numeric' }),
  })
}

/** "TUESDAY, DEC 22" */
export const longDay = (now = new Date()) =>
  now.toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' }).toUpperCase()

/** "November" for the month before now. */
export function lastMonthName(now = new Date()) {
  return new Date(now.getFullYear(), now.getMonth() - 1, 1).toLocaleDateString('en-US', { month: 'long' })
}

export const workStatusLabel: Record<string, string> = {
  assigned: 'Hired, not started',
  in_progress: 'In progress',
  completed: 'Delivered, awaiting approval',
  disputed: 'In dispute',
}

export const applicationLabel: Record<string, string> = {
  pending: 'Pending',
  accepted: 'Hired',
  rejected: 'Not selected',
}
