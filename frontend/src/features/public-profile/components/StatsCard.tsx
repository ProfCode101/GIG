import type { PublicProfile } from '../types'

/** The number boxes (labels and values come ready-made from the backend). */
export function StatsCard({ profile }: { profile: PublicProfile }) {
  return (
    <section aria-labelledby="stats-title" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <h2 id="stats-title" className="text-lg font-semibold">
        {profile.role === 'worker' ? 'Good work, consistently.' : 'A client people return to.'}
      </h2>
      <dl className="mt-3 divide-y divide-[#e6eeeb] text-sm">
        {profile.stats.map((stat) => (
          <div key={stat.label} className="flex justify-between py-2.5">
            <dt className="text-[#526d65]">{stat.label}</dt>
            <dd className="font-semibold">{stat.value}</dd>
          </div>
        ))}
      </dl>
      {profile.verified && (
        <p className="mt-3 inline-flex rounded-full bg-[#e6f6f1] px-3 py-1 text-xs font-semibold text-[#12684f]">
          ✓ Identity verified by GIG
        </p>
      )}
    </section>
  )
}
