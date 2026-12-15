type Props = {
  status?: 'good' | 'suspicious' | 'bad' | null
  state?: string
  reason?: string | null
  configured?: boolean
  retrying: boolean
  onRetry: () => void
}

export function JobModerationStatus({ status, state, reason, configured, retrying, onRetry }: Props) {
  const colors = status === 'bad' ? 'bg-red-50 text-red-800' : status === 'suspicious' ? 'bg-amber-50 text-amber-900' : status === 'good' ? 'bg-[#e6f6f1] text-[#12684f]' : 'bg-[#f2f6f5] text-[#526d65]'
  const label = status || (state === 'failed' ? 'Review unavailable' : state === 'not_requested' ? 'Review after funding' : 'Review pending')
  return <div className="mt-2 text-xs">
    <span className={`inline-block rounded-full px-2.5 py-1 font-semibold capitalize ${colors}`}>Moderation: {label}</span>
    {reason && <p className="mt-1 text-[#526d65]">{reason}</p>}
    {status === 'bad' && <p className="mt-1 text-red-700">Hidden from workers. You can cancel the job from its workspace to refund the held budget.</p>}
    {status === 'suspicious' && <p className="mt-1 text-[#526d65]">Flagged for review; still visible to workers.</p>}
    {!status && state !== 'not_requested' && !configured && <p className="mt-1 text-[#526d65]">Waiting for Gemini moderation to be configured.</p>}
    {!status && state === 'failed' && configured && <button type="button" disabled={retrying} onClick={onRetry} className="mt-1 font-semibold text-[#12684f] underline disabled:opacity-50">{retrying ? 'Queuing review…' : 'Retry review'}</button>}
  </div>
}
