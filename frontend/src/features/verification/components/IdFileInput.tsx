import { useId, useState } from 'react'
import { IdDocumentIcon } from './IdDocumentIcon'

type IdFileInputProps = {
  side: 'Front' | 'Back'
  file: File | null
  onSelect: (file: File) => void
}

export function IdFileInput({ side, file, onSelect }: IdFileInputProps) {
  const id = useId()
  const [error, setError] = useState('')

  function selectFile(selected: File) {
    if (!/\.(jpe?g|png|webp)$/i.test(selected.name)) {
      setError('Choose a JPG, PNG, or WebP file.')
    } else if (!selected.size || selected.size > 5 * 1024 * 1024) {
      setError('Choose a non-empty file up to 5 MiB.')
    } else {
      setError('')
      onSelect(selected)
    }
  }

  return (
    <div className="min-w-0">
      <label
        className={`relative flex min-h-40 cursor-pointer flex-col items-center justify-center gap-2.5 rounded-xl border p-4 text-center focus-within:ring-2 focus-within:ring-[#239f76] ${file ? 'border-[#239f76] bg-[#e6f6f1]' : 'border-dashed border-[#d7e2de] bg-[#f2f6f5] hover:border-[#239f76]'}`}
        onDragOver={(event) => event.preventDefault()}
        onDrop={(event) => {
          event.preventDefault()
          const selected = event.dataTransfer.files[0]
          if (selected) selectFile(selected)
        }}
      >
        <input
          type="file"
          accept=".jpg,.jpeg,.png,.webp"
          aria-label={`${side} of national ID`}
          aria-describedby={error ? id : undefined}
          className="sr-only"
          onChange={(event) => {
            const selected = event.currentTarget.files?.[0]
            if (selected) selectFile(selected)
            event.currentTarget.value = ''
          }}
        />
        <IdDocumentIcon selected={Boolean(file)} />
        <span className="text-sm font-semibold">{side} of national ID</span>
        <span className="max-w-full text-xs break-all text-[#526d65]">
          {file ? `${file.name} · ${Math.max(1, Math.round(file.size / 1024))} KB` : 'JPG, PNG or WebP · Max 5 MiB'}
        </span>
        <span className="text-xs font-semibold">{file ? '✓ Selected · Replace file' : 'Choose file or drag & drop'}</span>
      </label>
      {error && <p id={id} role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
    </div>
  )
}
