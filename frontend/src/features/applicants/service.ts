import type { MyJob } from './types'

export const taka = (amount: number) => `৳ ${amount.toLocaleString('en-BD')}`

export const progressSteps = ['Posted', 'Funded', 'In progress', 'Delivered', 'Completed'] as const

/** How far along the job is, as an index into progressSteps (-1 = cancelled). */
export function progressIndex(status: MyJob['status']) {
  switch (status) {
    case 'posted': return 0
    case 'funded': case 'assigned': return 1
    case 'in_progress': case 'disputed': return 2
    case 'completed': return 3
    case 'payment_released': return 4
    default: return -1
  }
}

const statusLabels: Record<MyJob['status'], string> = {
  posted: 'Waiting for funding',
  funded: 'Open for applications',
  assigned: 'Worker hired',
  in_progress: 'In progress',
  completed: 'Delivered',
  payment_released: 'Completed',
  disputed: 'In dispute',
  cancelled: 'Cancelled',
}

export const statusLabel = (status: MyJob['status']) => statusLabels[status] ?? status

export function duration(value: number, unit: string) {
  const single = unit.replace(/s$/, '')
  return `${value} ${value === 1 ? single : `${single}s`}`
}

export function shortDate(value: string) {
  return new Date(value).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
}

/** "Good morning" / "Good afternoon" / "Good evening" for the hour of the day. */
export function greeting(now = new Date()) {
  const hour = now.getHours()
  return hour < 12 ? 'Good morning' : hour < 17 ? 'Good afternoon' : 'Good evening'
}

/** "TUESDAY, DEC 22" */
export const longDay = (now = new Date()) =>
  now.toLocaleDateString('en-US', { weekday: 'long', month: 'short', day: 'numeric' }).toUpperCase()

/** "10:24 AM" today, "Yesterday", otherwise "Dec 20". */
export function whenShort(iso: string, now = new Date()) {
  const at = new Date(iso)
  const days = Math.floor((new Date(now.toDateString()).getTime() - new Date(at.toDateString()).getTime()) / 86_400_000)
  if (days <= 0) return at.toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit' })
  if (days === 1) return 'Yesterday'
  return at.toLocaleDateString('en-US', { month: 'short', day: 'numeric' })
}
