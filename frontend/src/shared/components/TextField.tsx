import type { ComponentProps, ReactNode } from 'react'

type TextFieldProps = Omit<ComponentProps<'input'>, 'id' | 'className'> & {
  id: string
  label: string
  hint?: ReactNode
  error?: string
  inputClassName?: string
}

export function TextField({ id, label, hint, error, inputClassName = '', ...inputProps }: TextFieldProps) {
  const hintId = `${id}-hint`
  const errorId = `${id}-error`
  const describedBy = [error && errorId, hint && hintId].filter(Boolean).join(' ') || undefined

  return (
    <div>
      <label htmlFor={id} className="text-sm font-semibold">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={Boolean(error)}
        aria-describedby={describedBy}
        className={`mt-2 block h-[50px] w-full rounded-xl border bg-white px-3.5 text-sm placeholder:text-[#7c938c] focus-visible:border-[#239f76] focus-visible:outline-1 focus-visible:outline-[#239f76] ${error ? 'border-red-600' : 'border-[#d7e2de]'} ${inputClassName}`}
        {...inputProps}
      />
      {error && (
        <p id={errorId} role="alert" className="mt-2 text-sm text-red-700">
          {error}
        </p>
      )}
      {hint && (
        <p id={hintId} className="mt-2 text-xs text-[#526d65]">
          {hint}
        </p>
      )}
    </div>
  )
}
