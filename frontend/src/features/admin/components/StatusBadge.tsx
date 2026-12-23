import { statusStyles } from '../service'
import type { VerificationStatus } from '../types'

export function StatusBadge({ status }: { status: VerificationStatus }) {
  const { label, className } = statusStyles[status]
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${className}`}>{label}</span>
}
