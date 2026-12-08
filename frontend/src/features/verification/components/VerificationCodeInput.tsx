import { useEffect, useRef } from 'react'

type VerificationCodeInputProps = {
  code: string
  error: string
  onChange: (value: string) => void
}

export function VerificationCodeInput({ code, error, onChange }: VerificationCodeInputProps) {
  const inputRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    inputRef.current?.focus()
  }, [])

  return (
    <div>
      <label htmlFor="verification-code" className="text-sm font-semibold">Verification code</label>
      <div className="group relative mt-2 grid w-full max-w-[444px] grid-cols-6 gap-2 sm:gap-3">
        <input
          ref={inputRef}
          id="verification-code"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          value={code}
          onChange={(event) => onChange(event.target.value)}
          aria-describedby={error ? 'verification-code-error' : 'verification-code-help verification-resend'}
          aria-invalid={Boolean(error)}
          className="absolute inset-0 z-10 h-full w-full cursor-text opacity-0"
          required
        />
        {Array.from({ length: 6 }, (_, index) => (
          <span
            aria-hidden="true"
            key={index}
            className={`grid h-[60px] place-items-center rounded-xl border border-[#d7e2de] bg-white text-2xl font-semibold ${index === Math.min(code.length, 5) ? 'group-focus-within:border-[#239f76] group-focus-within:ring-1 group-focus-within:ring-[#239f76]' : ''}`}
          >
            {code[index]}
          </span>
        ))}
      </div>
      {error && <p id="verification-code-error" role="alert" className="mt-2 text-sm text-red-700">{error}</p>}
    </div>
  )
}
