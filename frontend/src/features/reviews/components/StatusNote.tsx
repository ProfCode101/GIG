import { Link } from 'react-router'

export function LoadingNote({ text }: { text: string }) {
  return (
    <p role="status" className="py-10 text-sm text-[#526d65]">
      {text}
    </p>
  )
}

type ErrorNoteProps = {
  message: string
  signedOut?: boolean
  onRetry: () => void
}

export function ErrorNote({ message, signedOut = false, onRetry }: ErrorNoteProps) {
  return (
    <div role="alert" className="rounded-xl border border-[#e3b4ae] bg-[#fdf1ef] p-4 text-sm text-[#7a2218]">
      <p>{message}</p>
      <div className="mt-3 font-semibold">
        {signedOut ? (
          <Link to="/auth" className="underline underline-offset-4">Log in</Link>
        ) : (
          <button type="button" onClick={onRetry} className="cursor-pointer underline underline-offset-4">
            Try again
          </button>
        )}
      </div>
    </div>
  )
}
