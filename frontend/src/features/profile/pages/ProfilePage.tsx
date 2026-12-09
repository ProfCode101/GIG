import { Link, useNavigate } from 'react-router'
import { clearAccessToken } from '../../../shared/api/authToken'
import { useAccountSession } from '../../auth'
import { Button } from '../../../shared/components/Button'
import { describeArea } from '../areas'
import { ChangePasswordForm } from '../components/ChangePasswordForm'
import { PersonalDetailsForm } from '../components/PersonalDetailsForm'
import { ProfileSection } from '../components/ProfileSection'
import { ProfileSummaryCard } from '../components/ProfileSummaryCard'
import { SkillsForm } from '../components/SkillsForm'
import { useProfileData } from '../hooks'

export function ProfilePage() {
  const navigate = useNavigate()
  const { refreshAccount } = useAccountSession()
  const { state, retry, replaceProfile } = useProfileData()

  if (state.status === 'loading') {
    return (
      <p role="status" className="py-20 text-center text-[#526d65]">
        Loading your profile…
      </p>
    )
  }

  if (state.status === 'signed_out') {
    return (
      <div role="alert" className="mx-auto max-w-md py-20 text-center">
        <h1 className="text-2xl font-semibold">Sign in to see your profile</h1>
        <p className="mt-2 text-sm text-[#526d65]">Your session has ended or you haven’t signed in yet.</p>
        <Link to="/auth" className="mt-6 inline-block font-semibold text-[#12684f] underline">
          Go to sign in
        </Link>
      </div>
    )
  }

  if (state.status === 'error') {
    return (
      <div role="alert" className="mx-auto max-w-md py-20 text-center">
        <h1 className="text-2xl font-semibold">We couldn’t load your profile</h1>
        <p className="mt-2 text-sm text-[#526d65]">Check your connection and try again.</p>
        <Button className="mt-6" onClick={retry}>
          Try again
        </Button>
      </div>
    )
  }

  const { profile, skills, divisions } = state
  const isWorker = profile.roles.includes('worker')

  return (
    <>
      <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-4xl">Your profile</h1>
      <p className="mt-3 text-[15px] text-[#526d65]">Keep your details up to date so the right people can find and trust you.</p>

      <div className="mt-8 grid items-start gap-6 lg:grid-cols-[280px_minmax(0,1fr)] xl:grid-cols-[300px_minmax(0,1fr)] xl:gap-8">
        <ProfileSummaryCard profile={profile} areaLabel={describeArea(divisions, profile.areaId)} />

        <div className="space-y-6">
          <ProfileSection
            id="personal-details"
            title="Personal details"
            description="Your photo, name and area appear on your public profile."
          >
            <PersonalDetailsForm profile={profile} divisions={divisions} onSaved={(updated) => {
              replaceProfile(updated)
              if (updated.fullName !== profile.fullName) refreshAccount()
            }} />
          </ProfileSection>

          {isWorker && (
            <ProfileSection
              id="skills"
              title="Skills"
              description="Clients search by skill. Pick the services you actually offer."
            >
              <SkillsForm profile={profile} catalog={skills} onSaved={replaceProfile} />
            </ProfileSection>
          )}

          <ProfileSection
            id="verification"
            title="Verification"
            description={profile.verified ? 'Your identity is verified.' : 'Complete identity verification to build trust on GIG.'}
          >
            <Link to="/verification" className="inline-flex min-h-12 items-center rounded-xl bg-[#2bad80] px-5 py-3 text-sm font-semibold text-[#032f26] hover:bg-[#239f76]">
              {profile.verified ? 'View verification status' : 'Continue verification'}
            </Link>
          </ProfileSection>

          <ProfileSection id="password" title="Password" description="Changing your password signs you out everywhere else.">
            <ChangePasswordForm email={profile.email} />
            <Button variant="secondary" className="mt-5" onClick={() => {
              clearAccessToken()
              navigate('/', { replace: true })
            }}>Sign out</Button>
          </ProfileSection>
        </div>
      </div>
    </>
  )
}
