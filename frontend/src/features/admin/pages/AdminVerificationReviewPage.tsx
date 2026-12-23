import { useState } from 'react'
import type { ReactNode } from 'react'
import { Link, useParams } from 'react-router'
import { errorMessage } from '../../../shared/api/apiClient'
import { Avatar } from '../../../shared/components/Avatar'
import { Button } from '../../../shared/components/Button'
import { approveVerification, rejectVerification } from '../api'
import { RejectForm } from '../components/RejectForm'
import { StatusBadge } from '../components/StatusBadge'
import { useVerificationRequest } from '../hooks'
import { formatDate, formatScore, rejectionLabel } from '../service'
import type { RejectBody, RequestDetail } from '../types'

export function AdminVerificationReviewPage() {
  const { userId = '' } = useParams()
  const { detail, error, reload } = useVerificationRequest(userId)

  return (
    <section aria-labelledby="review-title">
      <Link to="/admin/verifications" className="text-sm font-semibold text-[#12684f] hover:underline">← Back to the queue</Link>
      {error && <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">{error}</p>}
      {!detail && !error && (
        <div role="status" className="mt-5 rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading request…</div>
      )}
      {detail && <Review key={detail.request_id ?? detail.user_id} detail={detail} onDecided={reload} />}
    </section>
  )
}

function Review({ detail, onDecided }: { detail: RequestDetail; onDecided: () => void }) {
  const [mode, setMode] = useState<'idle' | 'rejecting'>('idle')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState('')

  async function decide(action: () => Promise<unknown>, message: string) {
    setBusy(true)
    setError('')
    try {
      await action()
      setDone(message)
      setMode('idle')
      onDecided()
    } catch (cause) {
      setError(errorMessage(cause))
    } finally {
      setBusy(false)
    }
  }

  const approve = () => decide(() => approveVerification(detail.user_id), `${detail.full_name} is now verified.`)
  const reject = (body: RejectBody) => decide(() => rejectVerification(detail.user_id, body), `${detail.full_name}’s request was rejected. They can submit new documents.`)

  return (
    <>
      <div className="mt-5 flex flex-col gap-5 border-b border-[#d7e2de] pb-7 sm:flex-row sm:items-center">
        <Avatar name={detail.full_name} photoUrl={null} className="size-16 shrink-0 text-lg text-[#063830]" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h1 id="review-title" className="text-3xl font-semibold tracking-tight">{detail.full_name}</h1>
            <StatusBadge status={detail.verification_status} />
          </div>
          <p className="mt-1 text-sm text-[#526d65]">
            {detail.roles.length ? detail.roles.map((role) => (role === 'worker' ? 'Gig worker' : 'Client')).join(' & ') : 'No role'} · Registered {formatDate(detail.registered_at)}
          </p>
        </div>
      </div>

      {done && <p role="status" className="mt-5 rounded-xl bg-[#baf3e9] p-4 text-sm font-semibold text-[#063830]">✓ {done}</p>}
      {detail.flag_duplicate && (
        <p role="alert" className="mt-5 rounded-xl bg-red-50 p-4 text-sm text-red-800">
          <strong>Warning:</strong> this NID number is already used by a verified account{detail.duplicate_of_name ? ` (${detail.duplicate_of_name})` : ''}.
        </p>
      )}

      <div className="mt-6 grid gap-6 lg:grid-cols-[1fr_360px]">
        <div className="grid gap-6">
          {detail.request_id ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <Photo title="National ID (front)" src={detail.document_image} />
              <Photo title="Selfie" src={detail.selfie_image} />
            </div>
          ) : (
            <div className="rounded-2xl border border-dashed border-[#d7e2de] bg-white p-10 text-center">
              <p className="font-semibold">No documents yet</p>
              <p className="mt-1 text-sm text-[#526d65]">This member registered but hasn’t uploaded their national ID and selfie. You can approve them once they do.</p>
            </div>
          )}

          {detail.nid && (
            <Card title="Details confirmed from the NID">
              <Facts rows={[
                ['Name on NID', detail.nid.full_name, detail.nid.full_name.trim().toLowerCase() !== detail.full_name.trim().toLowerCase() ? 'Differs from account name' : undefined],
                ['NID number', detail.nid.nid_number],
                ['Date of birth', detail.nid.date_of_birth ?? '—'],
                ['Father’s name', detail.nid.father_name ?? '—'],
                ['Mother’s name', detail.nid.mother_name ?? '—'],
              ]} />
            </Card>
          )}
        </div>

        <div className="grid content-start gap-6">
          <Card title="Account">
            <Facts rows={[
              ['Email', detail.email ?? '—'],
              ['Phone', detail.phone ?? '—'],
              ['Email confirmed', formatDate(detail.email_verified_at)],
              ['Account status', detail.account_status.replace('_', ' ')],
            ]} />
          </Card>

          {detail.request_id && (
            <Card title="Automatic checks">
              <Facts rows={[
                ['Submitted', formatDate(detail.submitted_at)],
                ['Face match', `${formatScore(detail.face_match_score)} ${detail.face_match_result === 'match' ? '· match' : detail.face_match_result === 'no_match' ? '· no match' : ''}`, detail.face_match_result === 'no_match' ? 'Faces may not match' : undefined],
                ['Movement check', 'Passed'],
                ['Earlier submissions', String(detail.earlier_submissions)],
              ]} />
            </Card>
          )}

          {detail.verification_status === 'rejected' && (
            <Card title="Rejected">
              <Facts rows={[
                ['Reason', rejectionLabel(detail.rejection_reason_code)],
                ['Note', detail.rejection_note || '—'],
                ['Decided', formatDate(detail.reviewed_at)],
              ]} />
            </Card>
          )}
          {detail.verification_status === 'verified' && (
            <Card title="Approved">
              <Facts rows={[['Decided', formatDate(detail.reviewed_at)]]} />
            </Card>
          )}

          {detail.can_decide && (
            <div className="rounded-2xl border border-[#d7e2de] bg-white p-5">
              <h2 className="font-semibold">Your decision</h2>
              <p className="mt-1 text-xs leading-5 text-[#526d65]">Compare the ID photo with the selfie and the details. The member is told the result.</p>
              {error && <p role="alert" className="mt-3 rounded-xl bg-red-50 p-3 text-sm text-red-800">{error}</p>}
              {mode === 'idle' && (
                <div className="mt-4 grid gap-3">
                  <Button onClick={approve} disabled={busy}>{busy ? 'Approving…' : '✓ Approve and verify'}</Button>
                  <Button variant="secondary" onClick={() => setMode('rejecting')} disabled={busy} className="text-red-700">Reject…</Button>
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {detail.can_decide && mode === 'rejecting' && <RejectForm busy={busy} onCancel={() => setMode('idle')} onReject={reject} />}
    </>
  )
}

function Photo({ title, src }: { title: string; src: string | null }) {
  return (
    <figure className="overflow-hidden rounded-2xl border border-[#d7e2de] bg-white">
      {src ? (
        <a href={src} target="_blank" rel="noreferrer" title="Open full size">
          <img src={src} alt={title} className="aspect-[4/3] w-full bg-[#0b1f1a] object-contain" />
        </a>
      ) : (
        <div className="grid aspect-[4/3] place-items-center bg-[#f2f6f5] p-6 text-center text-sm text-[#526d65]">Image no longer available</div>
      )}
      <figcaption className="border-t border-[#d7e2de] px-4 py-3 text-sm font-semibold">{title}</figcaption>
    </figure>
  )
}

function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="rounded-2xl border border-[#d7e2de] bg-white p-5">
      <h2 className="font-semibold">{title}</h2>
      <div className="mt-3">{children}</div>
    </div>
  )
}

function Facts({ rows }: { rows: [string, string, string?][] }) {
  return (
    <dl className="grid gap-2 text-sm">
      {rows.map(([label, value, warning]) => (
        <div key={label} className="flex justify-between gap-4 border-b border-[#eef3f1] pb-2 last:border-0 last:pb-0">
          <dt className="text-[#526d65]">{label}</dt>
          <dd className="text-right font-medium break-words">
            {value}
            {warning && <span className="mt-0.5 block text-xs font-semibold text-red-700">{warning}</span>}
          </dd>
        </div>
      ))}
    </dl>
  )
}
