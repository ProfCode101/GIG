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
