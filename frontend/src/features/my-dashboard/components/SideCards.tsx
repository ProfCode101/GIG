import { Link } from 'react-router'
import { Avatar } from '../../../shared/components/Avatar'
import { publicProfilePath } from '../../public-profile'
import type { WorkerDashboard } from '../types'

export function ProfileCard({ profile }: { profile: WorkerDashboard['profile'] }) {
  return (
    <section aria-label="Your profile" className="rounded-2xl border border-[#d7e2de] bg-white p-5">
      <div className="flex items-center gap-3">
        <Avatar name={profile.full_name} photoUrl={null} className="size-11 text-sm" />
        <div className="min-w-0">
          <p className="font-semibold">
            {profile.full_name}
            {profile.verified && <span className="ml-1 text-[#2bad80]" aria-label="verified">✓</span>}
          </p>
          {profile.location && <p className="text-xs text-[#526d65]">{profile.location}</p>}
        </div>
      </div>
      {profile.verified ? (
        <p className="mt-3 inline-flex rounded-full border border-[#baf3e9] bg-[#e6f6f1] px-2.5 py-1 text-xs font-semibold text-[#12684f]">✓ Identity verified</p>
      ) : (
        <Link to="/verification" className="mt-3 inline-flex rounded-full bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 underline">
          Not verified yet. Verify to apply
        </Link>
      )}
      <p className="mt-4 text-sm">Your profile is {profile.completeness_percent}% complete.</p>
      <div className="mt-2 h-2 rounded-full bg-[#e6eeeb]" role="progressbar" aria-valuenow={profile.completeness_percent} aria-valuemin={0} aria-valuemax={100} aria-label="Profile completeness">
        <div className="h-2 rounded-full bg-[#2bad80]" style={{ width: `${profile.completeness_percent}%` }} />
      </div>
      {profile.missing.length > 0 && (
        <p className="mt-3 text-xs text-[#526d65]">Add {profile.missing.join(', ')} to help clients choose you.</p>
      )}
      <div className="mt-4 grid gap-2">
        <Link to="/profile" className="inline-flex min-h-10 items-center justify-center rounded-xl border border-[#d7e2de] text-sm font-semibold hover:bg-[#e6f6f1]">
          Edit profile
        </Link>
        <Link to={publicProfilePath(profile.user_id, 'worker')} className="text-center text-xs font-semibold text-[#12684f] underline">
          See your public profile
        </Link>
      </div>
    </section>
  )
}

export function ReputationCard({ reputation }: { reputation: WorkerDashboard['reputation'] }) {
  const rows = [
    ['Community rating', reputation.rating_average === null ? 'No reviews yet' : `${reputation.rating_average.toFixed(1)} / 5`],
    ['Reviews', String(reputation.rating_count)],
    ['Completed projects', String(reputation.completed_projects)],
    ['On-time delivery', reputation.on_time_delivery],
  ]
  return (
    <section aria-labelledby="reputation-title" className="rounded-2xl bg-[#c5f3e7] p-5">
      <h2 id="reputation-title" className="font-semibold">Your reputation, growing.</h2>
      <dl className="mt-4 space-y-3 text-sm">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between gap-3">
            <dt className="text-[#12684f]">{label}</dt>
            <dd className="font-semibold">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

export function WorkspaceTip() {
  return (
    <div className="rounded-2xl bg-[#c5f3e7] p-4 text-sm">
      <p className="font-semibold">Keep it all in one place</p>
      <p className="mt-1 text-xs text-[#12684f]">Use your GIG workspace for project updates and files. It helps keep your work protected.</p>
    </div>
  )
}
