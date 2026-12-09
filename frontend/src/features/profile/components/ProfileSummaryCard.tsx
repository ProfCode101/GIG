import type { Profile } from '../types'
import { Avatar } from '../../../shared/components/Avatar'

type ProfileSummaryCardProps = {
  profile: Profile
  areaLabel: string | null
}

const sections = [
  { href: '#personal-details', label: 'Personal details' },
  { href: '#skills', label: 'Skills', workerOnly: true },
  { href: '#verification', label: 'Verification' },
  { href: '#password', label: 'Password' },
]

export function ProfileSummaryCard({ profile, areaLabel }: ProfileSummaryCardProps) {
  const isWorker = profile.roles.includes('worker')
  const memberSince = new Date(profile.memberSince).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })

  return (
    <aside aria-label="Profile summary" className="rounded-2xl border border-[#d7e2de] bg-white p-6 lg:sticky lg:top-6">
      <div className="flex flex-col items-center text-center">
        <Avatar name={profile.fullName} photoUrl={profile.photoUrl} />
        <p className="mt-4 text-lg font-semibold break-words">{profile.fullName}</p>
        <p className="mt-1 text-sm text-[#526d65]">{areaLabel ?? 'No area set'}</p>

        <ul aria-label="Account" className="mt-4 flex flex-wrap justify-center gap-2 text-[11px] leading-tight font-semibold uppercase">
          {profile.verified && <li className="rounded-full bg-[#baf3e9] px-2.5 py-1.5">✓ Verified</li>}
          {profile.roles.map((role) => (
            <li key={role} className="rounded-full bg-[#f2f6f5] px-2.5 py-1.5">
              {role === 'worker' ? 'Gig worker' : 'Client'}
            </li>
          ))}
        </ul>
      </div>

      <dl className="mt-6 grid grid-cols-2 gap-3 border-t border-[#d7e2de] pt-5 text-center">
        {isWorker && (
          <>
            <div className="flex flex-col-reverse">
              <dt className="text-xs text-[#526d65]">rating</dt>
              <dd className="text-xl font-semibold">{profile.rating?.toFixed(1) ?? '—'}</dd>
            </div>
            <div className="flex flex-col-reverse">
              <dt className="text-xs text-[#526d65]">jobs done</dt>
              <dd className="text-xl font-semibold">{profile.completedJobs}</dd>
            </div>
          </>
        )}
        <div className="col-span-2 flex flex-col-reverse">
          <dt className="text-xs text-[#526d65]">member since</dt>
          <dd className="text-sm font-semibold">{memberSince}</dd>
        </div>
      </dl>

      <nav aria-label="Profile sections" className="mt-6 hidden border-t border-[#d7e2de] pt-5 lg:block">
        <ul className="space-y-1 text-sm">
          {sections
            .filter((section) => !section.workerOnly || isWorker)
            .map(({ href, label }) => (
              <li key={href}>
                <a href={href} className="block rounded-lg px-3 py-2 font-medium hover:bg-[#e6f6f1]">
                  {label}
                </a>
              </li>
            ))}
        </ul>
      </nav>
    </aside>
  )
}
