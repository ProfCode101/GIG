export type ProfileRole = 'client' | 'worker'

export type Skill = {
  id: number
  name: string
  category: string
}

export type Area = { id: number; name: string }
export type District = { id: number; name: string; areas: Area[] }
export type Division = { id: number; name: string; districts: District[] }

/** Where an area sits in the Division → District → Area hierarchy. */
export type AreaSelection = {
  divisionId: number | null
  districtId: number | null
  areaId: number | null
}

export type Profile = {
  id: string
  fullName: string
  email: string
  emailVerified: boolean
  mobile: string
  mobileVerified: boolean
  roles: ProfileRole[]
  verified: boolean
  photoUrl: string | null
  areaId: number | null
  memberSince: string
  rating: number | null
  completedJobs: number
  /** Worker-only fields. */
  bio: string
  skillIds: number[]
}

export type ProfileDetailsUpdate = {
  fullName: string
  areaId: number | null
  bio: string
  /** A new photo to upload, `null` to remove the current one, or `undefined` to keep it. */
  photo?: File | null
}

export type ChangePasswordResult =
  | { status: 'changed' }
  | { status: 'wrong_current_password' }
  | { status: 'same_password'; message: string }
  | { status: 'error'; message: string }

/** Photo edits before saving: a picked file with its preview, `null` to remove, `undefined` for no change. */
export type PhotoDraft = { file: File; previewUrl: string } | null | undefined
