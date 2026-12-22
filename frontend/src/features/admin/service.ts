import type { RejectionReason, VerificationStatus } from './types'

export const rejectionReasons: { code: RejectionReason; label: string; help: string }[] = [
  { code: 'blurry_document', label: 'Blurry or unreadable ID', help: 'The ID photo is too blurry, dark or cropped to read.' },
  { code: 'face_mismatch', label: 'Face doesn’t match', help: 'The selfie doesn’t match the photo on the ID.' },
  { code: 'document_expired', label: 'Invalid or expired ID', help: 'The document isn’t a valid national ID.' },
  { code: 'name_mismatch', label: 'Details don’t match', help: 'The name or details differ from the account.' },
  { code: 'suspected_fraud', label: 'Suspected fraud', help: 'The ID looks edited, or belongs to someone else.' },
  { code: 'other', label: 'Other', help: 'Explain the reason in the note.' },
]

export function rejectionLabel(code: RejectionReason | null): string {
  return rejectionReasons.find((reason) => reason.code === code)?.label ?? 'Not given'
}

export const statusTabs: { status: VerificationStatus; label: string }[] = [
  { status: 'pending', label: 'Waiting for review' },
  { status: 'not_submitted', label: 'No documents yet' },
  { status: 'rejected', label: 'Rejected' },
  { status: 'verified', label: 'Approved' },
]

export const statusStyles: Record<VerificationStatus, { label: string; className: string }> = {
  pending: { label: 'Waiting for review', className: 'bg-amber-100 text-amber-900' },
  not_submitted: { label: 'No documents yet', className: 'bg-[#eef3f1] text-[#435f57]' },
  rejected: { label: 'Rejected', className: 'bg-red-100 text-red-800' },
  verified: { label: '✓ Verified', className: 'bg-[#baf3e9] text-[#063830]' },
}

export function formatDate(value: string | null): string {
  if (!value) return '—'
  return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' })
}

export function formatScore(score: number | null): string {
  return score === null ? '—' : `${Math.round(score * 100)}%`
}
