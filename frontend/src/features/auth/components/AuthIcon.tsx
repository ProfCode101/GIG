import type { ReactNode } from 'react'

const paths = {
  arrowUpRight: <path d="M7 17 17 7M8 7h9v9" />,
  shieldCheck: <><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z" /><path d="m9 12 2 2 4-4" /></>,
  lock: <><rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" /></>,
  check: <path d="m5 12 5 5L20 7" />,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  userX: <><circle cx="9" cy="8" r="4" /><path d="M3 21v-1a6 6 0 0 1 6-6h1M16 16l5 5M21 16l-5 5" /></>,
  info: <><circle cx="12" cy="12" r="9" /><path d="M12 11v5M12 8h.01" /></>,
} satisfies Record<string, ReactNode>

export type AuthIconName = keyof typeof paths

type AuthIconProps = {
  name: AuthIconName
  className?: string
}

export function AuthIcon({ name, className = 'size-4' }: AuthIconProps) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className}
    >
      {paths[name]}
    </svg>
  )
}
