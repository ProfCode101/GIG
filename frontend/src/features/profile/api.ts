import type { ChangePasswordResult, Division, Profile, ProfileDetailsUpdate, Skill } from './types'

/*
 * Demo profile service.
 * The backend has no profile, skills, areas or change-password endpoints yet, so these functions
 * simulate them with data shaped like the database (users, gig_worker_profiles, worker_skills,
 * client_profiles.default_area_id, divisions → districts → areas). Replace the bodies with real
 * requests when the endpoints exist; components only depend on these signatures.
 */

export const demoInitialPassword = 'Password123!'
let demoPassword = demoInitialPassword
/** Matches the backend's `max_skills_per_worker` setting. */
export const maxSkillsPerWorker = 15
export const maxBioLength = 2000
export const maxPhotoBytes = 5 * 1024 * 1024
export const acceptedPhotoTypes = ['image/jpeg', 'image/png', 'image/webp']

let demoProfile: Profile = {
  id: 'demo-user',
  fullName: 'Alex Morgan',
  email: 'alex.morgan@gig.test',
  mobile: '+8801712345678',
  roles: ['client', 'worker'],
  verified: true,
  photoUrl: null,
  areaId: 101,
  memberSince: '2025-03-14',
  rating: 4.9,
  completedJobs: 48,
  bio: 'Brand designer with six years of experience helping small businesses look their best — logos, social media kits and packaging.',
  skillIds: [1, 2, 4],
}

const skills: Skill[] = [
  { id: 1, name: 'Logo design', category: 'Graphic Design' },
  { id: 2, name: 'Social media graphics', category: 'Graphic Design' },
  { id: 3, name: 'Packaging design', category: 'Graphic Design' },
  { id: 4, name: 'Adobe Illustrator', category: 'Graphic Design' },
  { id: 5, name: 'Website development', category: 'Web & IT' },
  { id: 6, name: 'WordPress', category: 'Web & IT' },
  { id: 7, name: 'Computer repair', category: 'Web & IT' },
  { id: 8, name: 'Math tutoring', category: 'Tutoring' },
  { id: 9, name: 'Physics tutoring', category: 'Tutoring' },
  { id: 10, name: 'English tutoring', category: 'Tutoring' },
  { id: 11, name: 'House cleaning', category: 'Cleaning' },
  { id: 12, name: 'Home shifting', category: 'Moving' },
  { id: 13, name: 'Plumbing', category: 'Home Repair' },
  { id: 14, name: 'Electrical wiring', category: 'Home Repair' },
  { id: 15, name: 'AC servicing', category: 'Home Repair' },
  { id: 16, name: 'Event photography', category: 'Photography' },
  { id: 17, name: 'Video editing', category: 'Photography' },
  { id: 18, name: 'Content writing', category: 'Writing' },
  { id: 19, name: 'Bangla–English translation', category: 'Writing' },
  { id: 20, name: 'Data entry', category: 'Writing' },
]

const divisions: Division[] = [
  {
    id: 1,
    name: 'Dhaka',
    districts: [
      {
        id: 10,
        name: 'Dhaka',
        areas: [
          { id: 101, name: 'Dhanmondi' },
          { id: 102, name: 'Gulshan' },
          { id: 103, name: 'Banani' },
          { id: 104, name: 'Mirpur' },
          { id: 105, name: 'Mohammadpur' },
          { id: 106, name: 'Uttara' },
        ],
      },
      { id: 11, name: 'Gazipur', areas: [{ id: 111, name: 'Gazipur Sadar' }, { id: 112, name: 'Tongi' }] },
    ],
  },
  {
    id: 2,
    name: 'Chattogram',
    districts: [
      {
        id: 20,
        name: 'Chattogram',
        areas: [
          { id: 201, name: 'Agrabad' },
          { id: 202, name: 'Halishahar' },
          { id: 203, name: 'Nasirabad' },
          { id: 204, name: 'Panchlaish' },
        ],
      },
    ],
  },
  {
    id: 3,
    name: 'Sylhet',
    districts: [{ id: 30, name: 'Sylhet', areas: [{ id: 301, name: 'Zindabazar' }, { id: 302, name: 'Ambarkhana' }] }],
  },
]

function simulateLatency(ms = 500) {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

export async function fetchProfile(): Promise<Profile> {
  await simulateLatency()
  return { ...demoProfile }
}

export async function fetchSkillCatalog(): Promise<Skill[]> {
  await simulateLatency()
  return skills
}

export async function fetchDivisions(): Promise<Division[]> {
  await simulateLatency()
  return divisions
}

export async function updateProfileDetails(update: ProfileDetailsUpdate): Promise<Profile> {
  await simulateLatency(700)

  let photoUrl = demoProfile.photoUrl
  if (update.photo === null) photoUrl = null
  // A real upload would return a stored file URL; the demo keeps a local preview URL instead.
  if (update.photo) photoUrl = URL.createObjectURL(update.photo)

  demoProfile = { ...demoProfile, fullName: update.fullName, areaId: update.areaId, bio: update.bio, photoUrl }
  return { ...demoProfile }
}

export async function updateWorkerSkills(skillIds: number[]): Promise<Profile> {
  await simulateLatency(700)
  demoProfile = { ...demoProfile, skillIds: [...skillIds] }
  return { ...demoProfile }
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<ChangePasswordResult> {
  await simulateLatency(700)
  if (currentPassword !== demoPassword) return { status: 'wrong_current_password' }
  demoPassword = newPassword
  return { status: 'changed' }
}
