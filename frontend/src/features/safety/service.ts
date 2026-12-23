import type { ActivityGroup, ReportReason } from './types'

export const reportReasons: { code: ReportReason; label: string; help: string }[] = [
  { code: 'harassment', label: 'Harassment or abuse', help: 'Rude, threatening or abusive messages or behaviour.' },
  { code: 'scam', label: 'Scam or payment outside GIG', help: 'Asked to pay or be paid outside escrow, or tried to cheat.' },
  { code: 'fake_profile', label: 'Fake profile', help: 'Pretending to be someone else, or fake details.' },
  { code: 'inappropriate_content', label: 'Inappropriate content', help: 'Offensive posts, photos or task details.' },
  { code: 'other', label: 'Something else', help: 'Tell us what happened below.' },
]

export function reasonLabel(code: ReportReason): string {
  return reportReasons.find((reason) => reason.code === code)?.label ?? 'Other'
}

export const activityGroups: { group: ActivityGroup; label: string }[] = [
  { group: 'client', label: 'Jobs I posted' },
  { group: 'worker', label: 'Work I did' },
  { group: 'payments', label: 'Payments' },
  { group: 'reviews', label: 'Reviews' },
  { group: 'safety', label: 'Safety' },
  { group: 'account', label: 'Account' },
]

// One mark per group: the icon and the group's name together carry the meaning, never colour alone.
export const groupStyle: Record<ActivityGroup, { icon: string; className: string; label: string }> = {
  client: { icon: '▦', className: 'bg-[#e6f6f1] text-[#12684f]', label: 'Client' },
  worker: { icon: '⚒', className: 'bg-[#eef3f1] text-[#203c35]', label: 'Worker' },
  payments: { icon: '৳', className: 'bg-[#c5f3e7] text-[#03332b]', label: 'Payment' },
  reviews: { icon: '★', className: 'bg-amber-50 text-amber-900', label: 'Review' },
  safety: { icon: '⚑', className: 'bg-red-50 text-red-800', label: 'Safety' },
  account: { icon: '◎', className: 'bg-[#f2f6f5] text-[#435f57]', label: 'Account' },
}

export function taka(amount: number): string {
  return `৳${amount.toLocaleString('en-US')}`
}

export function dayLabel(value: string): string {
  const day = new Date(value)
  const today = new Date()
  const yesterday = new Date()
  yesterday.setDate(today.getDate() - 1)
  if (day.toDateString() === today.toDateString()) return 'Today'
  if (day.toDateString() === yesterday.toDateString()) return 'Yesterday'
  return day.toLocaleDateString(undefined, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
}

export function timeLabel(value: string): string {
  return new Date(value).toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })
}

export function dateTime(value: string | null): string {
  if (!value) return '—'
  return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

/** Groups the timeline by calendar day, keeping the newest-first order. */
export function byDay<T extends { at: string }>(items: T[]): { day: string; items: T[] }[] {
  const days: { day: string; items: T[] }[] = []
  for (const item of items) {
    const day = dayLabel(item.at)
    const last = days[days.length - 1]
    if (last && last.day === day) last.items.push(item)
    else days.push({ day, items: [item] })
  }
  return days
}
