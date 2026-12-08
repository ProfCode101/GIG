import type { ReactNode } from 'react'
import { AuthIcon } from './AuthIcon'

export function DemoHint({ children }: { children: ReactNode }) {
  return (
    <div className="mt-6 flex items-start gap-3 rounded-xl bg-[#e6f6f1] p-4 text-xs text-[#435f57]">
      <AuthIcon name="info" className="mt-0.5 size-4 shrink-0 text-[#063830]" />
      <div className="min-w-0 break-words">
        <p className="font-semibold text-[#063830]">Demo mode · email delivery is simulated</p>
        <div className="mt-1">{children}</div>
      </div>
    </div>
  )
}
