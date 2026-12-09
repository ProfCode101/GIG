import { useRef, useState } from 'react'
import type { ChangeEvent } from 'react'
import { acceptedPhotoTypes, maxPhotoBytes } from '../api'
import type { PhotoDraft } from '../types'
import { Avatar } from '../../../shared/components/Avatar'

type PhotoPickerProps = {
  name: string
  savedUrl: string | null
  draft: PhotoDraft
  onChange: (draft: PhotoDraft) => void
  /** Upload is not available yet: show the avatar only. */
  disabled?: boolean
}

export function PhotoPicker({ name, savedUrl, draft, onChange, disabled = false }: PhotoPickerProps) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [error, setError] = useState('')
  const shownUrl = draft === undefined ? savedUrl : (draft?.previewUrl ?? null)

  function replaceDraft(next: PhotoDraft) {
    if (draft) URL.revokeObjectURL(draft.previewUrl)
    onChange(next)
  }

  function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0]
    event.target.value = '' // allow picking the same file again
    if (!file) return

    if (!acceptedPhotoTypes.includes(file.type)) {
      setError('Choose a JPG, PNG or WebP image.')
      return
    }
    if (file.size > maxPhotoBytes) {
      setError('That image is larger than 5 MB. Choose a smaller one.')
      return
    }

    setError('')
    replaceDraft({ file, previewUrl: URL.createObjectURL(file) })
  }

  if (disabled) {
    return (
      <fieldset>
        <legend className="text-sm font-semibold">Profile photo</legend>
        <div className="mt-3 flex flex-wrap items-center gap-5">
          <Avatar name={name} photoUrl={savedUrl} className="size-20 text-xl" />
          <p className="text-xs text-[#526d65]">Photo upload is coming soon.</p>
        </div>
      </fieldset>
    )
  }

  return (
    <fieldset>
      <legend className="text-sm font-semibold">Profile photo</legend>
      <div className="mt-3 flex flex-wrap items-center gap-5">
        <Avatar name={name} photoUrl={shownUrl} className="size-20 text-xl" />
        <div>
          <div className="flex flex-wrap gap-2">
            <input
              ref={inputRef}
              id="profile-photo"
              type="file"
              accept={acceptedPhotoTypes.join(',')}
              onChange={handleFile}
              aria-describedby="profile-photo-help"
              className="sr-only"
            />
            <button
              type="button"
              onClick={() => inputRef.current?.click()}
              className="cursor-pointer rounded-xl border border-[#d7e2de] bg-white px-4 py-2.5 text-sm font-semibold hover:bg-[#e6f6f1]"
            >
              {shownUrl ? 'Change photo' : 'Upload photo'}
            </button>
            {shownUrl && (
              <button
                type="button"
                onClick={() => replaceDraft(savedUrl ? null : undefined)}
                className="cursor-pointer rounded-xl px-4 py-2.5 text-sm font-semibold text-red-700 hover:bg-red-50"
              >
                Remove
              </button>
            )}
            {draft !== undefined && (
              <button
                type="button"
                onClick={() => replaceDraft(undefined)}
                className="cursor-pointer rounded-xl px-4 py-2.5 text-sm font-semibold hover:bg-[#f2f6f5]"
              >
                Undo
              </button>
            )}
          </div>
          <p id="profile-photo-help" className="mt-2 text-xs text-[#526d65]">
            {draft ? `New photo selected: ${draft.file.name}. ` : ''}
            {draft === null ? 'Photo will be removed when you save. ' : ''}
            JPG, PNG or WebP, up to 5 MB. A clear photo of your face builds trust.
          </p>
          {error && (
            <p role="alert" className="mt-1 text-sm text-red-700">
              {error}
            </p>
          )}
        </div>
      </div>
    </fieldset>
  )
}
