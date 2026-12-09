import { useState } from 'react'
import type { FormEvent } from 'react'
import { Button } from '../../../shared/components/Button'
import { TextField } from '../../../shared/components/TextField'
import { errorMessage } from '../../../shared/api/apiClient'
import { maxBioLength, photoUploadEnabled, updateProfileDetails } from '../api'
import { findAreaSelection } from '../areas'
import type { AreaSelection, Division, PhotoDraft, Profile } from '../types'
import { AreaSelect } from './AreaSelect'
import { PhotoPicker } from './PhotoPicker'
import { SaveStatus } from './SaveStatus'

const maxNameLength = 100

type PersonalDetailsFormProps = {
  profile: Profile
  divisions: Division[]
  onSaved: (profile: Profile) => void
}

export function PersonalDetailsForm({ profile, divisions, onSaved }: PersonalDetailsFormProps) {
  const isWorker = profile.roles.includes('worker')
  const [fullName, setFullName] = useState(profile.fullName)
  const [bio, setBio] = useState(profile.bio)
  const [area, setArea] = useState<AreaSelection>(() => findAreaSelection(divisions, profile.areaId))
  const [photo, setPhoto] = useState<PhotoDraft>(undefined)
  const [saving, setSaving] = useState(false)
  const [status, setStatus] = useState({ message: '', tone: 'success' as 'success' | 'error' })

  const trimmedName = fullName.trim()
  const nameError = trimmedName ? '' : 'Enter your full name.'
  const areaIncomplete = area.divisionId !== null && area.areaId === null
  const dirty =
    trimmedName !== profile.fullName ||
    bio.trim() !== profile.bio ||
    area.areaId !== profile.areaId ||
    photo !== undefined

  function edit<T>(setter: (value: T) => void) {
    return (value: T) => {
      setter(value)
      setStatus({ message: '', tone: 'success' })
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (nameError || areaIncomplete) return

    setSaving(true)
    try {
      const saved = await updateProfileDetails({
        fullName: trimmedName,
        areaId: area.areaId,
        bio: bio.trim(),
        photo: photo === undefined ? undefined : (photo?.file ?? null),
      })
      if (photo) URL.revokeObjectURL(photo.previewUrl)
      setPhoto(undefined)
      setFullName(saved.fullName)
      setBio(saved.bio)
      onSaved(saved)
      setStatus({ message: 'Profile saved.', tone: 'success' })
    } catch (error) {
      setStatus({ message: `We couldn’t save your changes. ${errorMessage(error)}`, tone: 'error' })
    } finally {
      setSaving(false)
    }
  }

  function handleDiscard() {
    if (photo) URL.revokeObjectURL(photo.previewUrl)
    setPhoto(undefined)
    setFullName(profile.fullName)
    setBio(profile.bio)
    setArea(findAreaSelection(divisions, profile.areaId))
    setStatus({ message: '', tone: 'success' })
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="space-y-6">
      <PhotoPicker
        name={fullName}
        savedUrl={profile.photoUrl}
        draft={photo}
        onChange={edit(setPhoto)}
        disabled={!photoUploadEnabled}
      />

      <TextField
        id="profile-name"
        label="Full name"
        autoComplete="name"
        maxLength={maxNameLength}
        value={fullName}
        onChange={(event) => edit(setFullName)(event.target.value)}
        error={nameError}
        hint="Use the name on your national ID so clients can trust who they’re hiring."
        required
      />

      <div className="grid gap-6 sm:grid-cols-2">
        <TextField
          id="profile-email"
          label="Email"
          type="email"
          value={profile.email}
          readOnly
          hint={profile.emailVerified ? 'Verified · can’t be changed.' : 'Not verified yet · can’t be changed here.'}
          inputClassName="bg-[#f2f6f5] text-[#526d65]"
        />
        <TextField
          id="profile-mobile"
          label="Mobile number"
          type="tel"
          value={profile.mobile}
          readOnly
          hint={profile.mobileVerified ? 'Verified · can’t be changed.' : 'Not verified yet · can’t be changed here.'}
          inputClassName="bg-[#f2f6f5] text-[#526d65]"
        />
      </div>

      <div>
        <AreaSelect divisions={divisions} value={area} onChange={edit(setArea)} />
        {areaIncomplete && (
          <p role="alert" className="mt-2 text-sm text-red-700">
            Finish choosing your area, or clear the division to leave it empty.
          </p>
        )}
      </div>

      {isWorker && (
        <div>
          <label htmlFor="profile-bio" className="text-sm font-semibold">
            About you
          </label>
          <textarea
            id="profile-bio"
            rows={5}
            maxLength={maxBioLength}
            value={bio}
            onChange={(event) => edit(setBio)(event.target.value)}
            aria-describedby="profile-bio-help"
            placeholder="Tell clients about your experience and the kind of work you enjoy."
            className="mt-2 block w-full rounded-xl border border-[#d7e2de] bg-white px-3.5 py-3 text-sm leading-relaxed placeholder:text-[#7c938c] focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76]"
          />
          <p id="profile-bio-help" className="mt-2 flex justify-between gap-4 text-xs text-[#526d65]">
            <span>Shown on your public worker profile.</span>
            <span className="tabular-nums">
              {bio.length}/{maxBioLength}
            </span>
          </p>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-3 border-t border-[#d7e2de] pt-6">
        <Button type="submit" disabled={!dirty || saving || Boolean(nameError) || areaIncomplete}>
          {saving ? 'Saving…' : 'Save changes'}
        </Button>
        {dirty && !saving && (
          <Button variant="secondary" onClick={handleDiscard}>
            Discard
          </Button>
        )}
        <SaveStatus message={status.message} tone={status.tone} />
      </div>
    </form>
  )
}
