import { ApiError, apiGet, apiPatch, apiPost, apiPut, errorMessage } from '../../shared/api/apiClient'
import { setAccessToken } from '../../shared/api/authToken'
import type { ChangePasswordResult, Division, Profile, ProfileDetailsUpdate, Skill } from './types'

/** Matches the backend's `max_skills_per_worker` setting. */
export const maxSkillsPerWorker = 15
export const maxBioLength = 2000
export const maxPhotoBytes = 5 * 1024 * 1024
export const acceptedPhotoTypes = ['image/jpeg', 'image/png', 'image/webp']
/** Photo upload has no backend yet: the picker is shown but disabled. */
export const photoUploadEnabled = false

type ProfileResponse = {
  id: string
  full_name: string
  email: string | null
  email_verified: boolean
  mobile: string | null
  mobile_verified: boolean
  roles: Profile['roles']
  verified: boolean
  photo_url: string | null
  area_id: number | null
  member_since: string
  rating: number | null
  completed_jobs: number
  bio: string
  skill_ids: number[]
}

function toProfile(reply: ProfileResponse): Profile {
  return {
    id: reply.id,
    fullName: reply.full_name,
    email: reply.email ?? '',
    emailVerified: reply.email_verified,
    mobile: reply.mobile ?? '',
    mobileVerified: reply.mobile_verified,
    roles: reply.roles,
    verified: reply.verified,
    photoUrl: reply.photo_url,
    areaId: reply.area_id,
    memberSince: reply.member_since,
    rating: reply.rating,
    completedJobs: reply.completed_jobs,
    bio: reply.bio,
    skillIds: reply.skill_ids,
  }
}

export async function fetchProfile(): Promise<Profile> {
  return toProfile(await apiGet<ProfileResponse>('/profile/me'))
}

export async function fetchSkillCatalog(): Promise<Skill[]> {
  return apiGet<Skill[]>('/catalog/skills')
}

export async function fetchDivisions(): Promise<Division[]> {
  return apiGet<Division[]>('/locations/divisions')
}

/** Saves name, area and bio. Throws ApiError with a user-facing message on failure. */
export async function updateProfileDetails(update: ProfileDetailsUpdate): Promise<Profile> {
  const reply = await apiPatch<ProfileResponse>('/profile/me', {
    full_name: update.fullName,
    area_id: update.areaId,
    bio: update.bio,
  })
  return toProfile(reply)
}

/** Replaces the worker's skills. Throws ApiError with a user-facing message on failure. */
export async function updateWorkerSkills(skillIds: number[]): Promise<Profile> {
  return toProfile(await apiPut<ProfileResponse>('/profile/me/skills', { skill_ids: skillIds }))
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<ChangePasswordResult> {
  try {
    const reply = await apiPost<{ access_token: string }>('/auth/password/change', {
      current_password: currentPassword,
      new_password: newPassword,
    })
    // Older tokens (including the one just used) stop working: keep this tab signed in.
    setAccessToken(reply.access_token)
    return { status: 'changed' }
  } catch (error) {
    if (error instanceof ApiError) {
      if (error.code === 'wrong_current_password') return { status: 'wrong_current_password' }
      if (error.code === 'same_password') return { status: 'same_password', message: error.message }
    }
    return { status: 'error', message: errorMessage(error) }
  }
}
