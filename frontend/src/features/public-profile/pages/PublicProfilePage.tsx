import { Link, useParams, useSearchParams } from 'react-router'
import { Avatar } from '../../../shared/components/Avatar'
import { Button } from '../../../shared/components/Button'
import { useAccountSession } from '../../auth'
import { ProfileMenu } from '../../safety'
import { RatingCard } from '../components/RatingCard'
import { ReviewCard } from '../components/ReviewCard'
import { Stars } from '../components/Stars'
import { StatsCard } from '../components/StatsCard'
import { useReviewList, usePublicProfile } from '../hooks'
import { monthYear, publicProfilePath, taka } from '../service'
import type { ProfileRole, PublicProfile } from '../types'

// The /profiles/:userId page. Layout:
//   ProfileHeader (name, rating, skills, "View as client" switch)
//   left column:  About (workers), SelectedWork (portfolio), CompletedTasks, Reviews
//   right column: StatsCard (number boxes), RatingCard (star bars)
// All data arrives in one request through usePublicProfile.

export function PublicProfilePage() {
  const { userId = '' } = useParams() // from the URL /profiles/:userId
  const [searchParams] = useSearchParams()
  // ?role=worker|client; anything else is ignored and the backend picks the side.
  const asked = searchParams.get('role')
  const role: ProfileRole | null = asked === 'worker' || asked === 'client' ? asked : null
  const { profile, error, loading } = usePublicProfile(userId, role)

  // Error (e.g. 404 "This profile was not found", 403 not verified yet), then loading, then the page.
  if (error) {
    return (
      <section className="mx-auto max-w-3xl rounded-2xl border border-[#d7e2de] bg-white p-8">
        <h1 className="text-2xl font-semibold">Profile not available</h1>
        <p role="alert" className="mt-3 text-sm text-[#526d65]">{error}</p>
        <Link to="/" className="mt-4 inline-block font-semibold text-[#12684f] underline">Back to home</Link>
      </section>
    )
  }
  if (loading || !profile) {
    return <div role="status" className="rounded-2xl bg-white p-10 text-center text-sm text-[#526d65]">Loading profile…</div>
  }
  // key: switching between the worker and client side starts the review list again
  return <Profile key={`${profile.user_id}|${profile.role}`} profile={profile} />
}

/** The page once the profile has loaded. */
function Profile({ profile }: { profile: PublicProfile }) {
  const worker = profile.role === 'worker'
  const otherRole: ProfileRole = worker ? 'client' : 'worker'

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <ProfileHeader profile={profile} otherRole={profile.roles.includes(otherRole) ? otherRole : null} />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0 space-y-6">
          {worker && (
            <section aria-labelledby="about-title" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
              <h2 id="about-title" className="text-lg font-semibold">About {profile.full_name.split(' ')[0]}</h2>
              <p className="mt-3 text-sm leading-6 whitespace-pre-line text-[#203c35]">
                {profile.bio || 'This worker hasn’t written about themselves yet.'}
              </p>
            </section>
          )}

          {profile.portfolio.length > 0 && <SelectedWork profile={profile} />}

          <CompletedTasks profile={profile} />

          <Reviews profile={profile} />
        </div>

        <aside className="space-y-6">
          <StatsCard profile={profile} />
          <RatingCard rating={profile.rating} />
          <p className="rounded-2xl bg-[#c5f3e7] p-5 text-sm leading-6 text-[#03332b]">
            <strong className="block">Hire with confidence</strong>
            Every GIG member’s identity is checked by an admin, and payments stay in escrow until the work is approved.
          </p>
        </aside>
      </div>
    </div>
  )
}

/** The green top card. otherRole is set only if the person also has the other side. */
function ProfileHeader({ profile, otherRole }: { profile: PublicProfile; otherRole: ProfileRole | null }) {
  const worker = profile.role === 'worker'
  const { session } = useAccountSession()
  // The "..." menu (report or block, from the safety feature) is not shown on my own profile.
  const showMenu = session.status === 'authenticated' && !profile.is_me
  return (
    <section className="relative rounded-2xl bg-[#c5f3e7] p-6 sm:p-8">
      {showMenu && (
        <div className="absolute top-4 right-4 sm:top-5 sm:right-5">
          <ProfileMenu userId={profile.user_id} fullName={profile.full_name} />
        </div>
      )}
      <div className={`flex flex-col gap-6 md:flex-row md:items-start ${showMenu ? 'pr-12' : ''}`}>
        <Avatar name={profile.full_name} photoUrl={null} className="size-24 text-2xl text-[#063830]" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-3xl font-semibold tracking-tight break-words">{profile.full_name}</h1>
            {profile.verified && (
              <span className="rounded-full bg-white px-2.5 py-1 text-xs font-semibold text-[#12684f]">✓ Verified</span>
            )}
          </div>
          <p className="mt-2 text-[#203c35]">{worker ? 'Gig worker' : 'Client'} on GIG</p>
          <p className="mt-2 text-sm text-[#526d65]">
            {[profile.location, `Member since ${monthYear(profile.member_since)}`].filter(Boolean).join(' · ')}
          </p>
          <p className="mt-3 text-sm">
            <Stars rating={profile.rating.average} />{' '}
            <span className="font-semibold">
              {profile.rating.count ? `${profile.rating.average?.toFixed(1)} · ${profile.rating.count} review${profile.rating.count === 1 ? '' : 's'}` : 'No reviews yet'}
            </span>
          </p>
          {profile.skills.length > 0 && (
            <ul aria-label="Skills" className="mt-4 flex flex-wrap gap-2">
              {profile.skills.map((skill) => (
                <li key={skill.id} className="rounded-full bg-white px-3 py-1 text-xs font-semibold">{skill.name}</li>
              ))}
            </ul>
          )}
        </div>
        <div className="flex shrink-0 flex-col gap-3 md:w-52">
          {otherRole && (
            <Link
              to={publicProfilePath(profile.user_id, otherRole)}
              className="inline-flex min-h-11 items-center justify-center rounded-xl bg-[#2bad80] px-4 text-sm font-semibold text-[#032f26] hover:bg-[#39c094]"
            >
              View as {otherRole === 'worker' ? 'gig worker' : 'client'}
            </Link>
          )}
          {profile.is_me && (
            <Link
              to="/profile"
              className="inline-flex min-h-11 items-center justify-center rounded-xl bg-white px-4 text-sm font-semibold text-[#03332b] hover:bg-[#f2f6f5]"
            >
              Edit my details
            </Link>
          )}
          {profile.is_me && <p className="text-center text-xs text-[#526d65]">This is how others see you.</p>}
        </div>
      </div>
    </section>
  )
}

/** The worker's portfolio cards. */
function SelectedWork({ profile }: { profile: PublicProfile }) {
  return (
    <section aria-labelledby="work-title">
      <h2 id="work-title" className="text-xl font-semibold">Selected work</h2>
      <ul className="mt-4 grid gap-4 sm:grid-cols-2">
        {profile.portfolio.map((item, index) => (
          <li key={item.id} className="overflow-hidden rounded-2xl border border-[#d7e2de] bg-white">
            <div
              aria-hidden="true"
              className={`grid h-36 place-items-center text-4xl font-semibold text-white/90 ${index % 2 ? 'bg-[#12684f]' : 'bg-[#2bad80]'}`}
            >
              {item.title.charAt(0)}
            </div>
            <div className="p-4">
              <p className="font-semibold">
                {item.link ? <a href={item.link} target="_blank" rel="noreferrer noopener" className="hover:underline">{item.title}</a> : item.title}
              </p>
              {item.category && <p className="mt-1 text-xs text-[#526d65]">{item.category}</p>}
              {item.description && <p className="mt-2 text-sm text-[#203c35]">{item.description}</p>}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

/** The latest finished tasks (payment released), with "Showing 5 of N". */
function CompletedTasks({ profile }: { profile: PublicProfile }) {
  return (
    <section aria-labelledby="tasks-title" className="rounded-2xl border border-[#d7e2de] bg-white p-6">
      <h2 id="tasks-title" className="text-lg font-semibold">Recent completed tasks</h2>
      {profile.completed_tasks.length === 0 ? (
        <p className="mt-3 text-sm text-[#526d65]">No completed tasks yet.</p>
      ) : (
        <ul className="mt-2 divide-y divide-[#e6eeeb]">
          {profile.completed_tasks.map((task) => (
            <li key={task.job_id} className="py-4">
              <p className="font-semibold">{task.title}</p>
              <p className="mt-1 text-xs text-[#526d65]">
                {[taka(task.amount_taka), task.category, task.completed_at && `Completed ${monthYear(task.completed_at)}`]
                  .filter(Boolean)
                  .join(' · ')}
              </p>
              <span className="mt-2 inline-flex rounded-full bg-[#e6f6f1] px-2.5 py-1 text-xs font-semibold text-[#12684f]">Completed</span>
            </li>
          ))}
        </ul>
      )}
      {profile.completed_total > profile.completed_tasks.length && (
        <p className="mt-2 text-xs text-[#526d65]">
          Showing the latest {profile.completed_tasks.length} of {profile.completed_total} completed tasks.
        </p>
      )}
    </section>
  )
}

/** The review list with a "Show more reviews" button while some are not loaded yet. */
function Reviews({ profile }: { profile: PublicProfile }) {
  const { reviews, total, loadMore, loading, error } = useReviewList(profile)
  return (
    <section aria-labelledby="reviews-title">
      <h2 id="reviews-title" className="text-xl font-semibold">
        {profile.role === 'worker' ? 'Words from clients' : 'Words from gig workers'}
      </h2>
      {reviews.length === 0 ? (
        <p className="mt-3 rounded-2xl border border-[#d7e2de] bg-white p-6 text-sm text-[#526d65]">
          No reviews yet. Reviews appear after a finished task.
        </p>
      ) : (
        <div className="mt-4 space-y-4">
          {/* canReply: the reply box shows only on my own profile (every review here is about me) */}
          {reviews.map((review) => <ReviewCard key={review.id} review={review} canReply={profile.is_me} />)}
        </div>
      )}
      {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
      {reviews.length < total && (
        <Button variant="secondary" className="mt-4 w-full" disabled={loading} onClick={() => void loadMore()}>
          {loading ? 'Loading…' : `Show more reviews (${total - reviews.length} more)`}
        </Button>
      )}
    </section>
  )
}
