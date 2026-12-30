import { useNotificationPreferences } from '../hooks'
import type { NotificationPreference } from '../types'

// The "Email me about" panel on /notifications. Data and saving come from useNotificationPreferences.

/** One on/off switch: a real checkbox (hidden) styled as a slider. */
function Switch({ item, disabled, onChange }: { item: NotificationPreference; disabled: boolean; onChange: (on: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center justify-between gap-4 py-3">
      <span className="text-sm font-medium">{item.title}</span>
      <input
        type="checkbox"
        role="switch"
        checked={item.email_enabled}
        disabled={disabled}
        onChange={(event) => onChange(event.target.checked)}
        className="peer sr-only"
      />
      <span
        aria-hidden="true"
        className="relative h-6 w-11 shrink-0 rounded-full bg-[#c9d6d2] transition-colors peer-checked:bg-[#2bad80] peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-[#137a59] peer-disabled:opacity-60 after:absolute after:top-0.5 after:left-0.5 after:size-5 after:rounded-full after:bg-white after:shadow after:transition-transform peer-checked:after:translate-x-5"
      />
    </label>
  )
}

export function EmailPreferences() {
  const { items, error, saving, savedType, toggle } = useNotificationPreferences()
  // Optional types get switches; mandatory ones are only listed under "Always emailed".
  const optional = items?.filter((item) => !item.mandatory) ?? []
  const alwaysEmailed = items?.filter((item) => item.mandatory && item.email_enabled) ?? []
  const savedTitle = items?.find((item) => item.type === savedType)?.title

  return (
    <section aria-labelledby="email-preferences-title" className="rounded-2xl border border-[#d7e2de] bg-white p-5 sm:p-6">
      <h2 id="email-preferences-title" className="text-lg font-semibold">Email me about</h2>
      <p className="mt-1 text-sm leading-relaxed text-[#526d65]">
        Every update appears here in your notifications. Choose which ones should also arrive by email.
      </p>

      {!items && !error && <p role="status" className="mt-4 text-sm text-[#526d65]">Loading your preferences…</p>}
      {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}

      {optional.length > 0 && (
        <div className="mt-3 divide-y divide-[#d7e2de]">
          {optional.map((item) => (
            <Switch key={item.type} item={item} disabled={saving !== null} onChange={(on) => toggle(item.type, on)} />
          ))}
        </div>
      )}
      <p role="status" className="mt-2 min-h-5 text-xs text-[#12684f]">
        {saving ? 'Saving…' : savedTitle ? `Saved “${savedTitle}”.` : ''}
      </p>

      {alwaysEmailed.length > 0 && (
        <details className="mt-3 rounded-xl bg-[#f2f6f5] px-4 py-3 text-sm">
          <summary className="cursor-pointer font-semibold">Always emailed ({alwaysEmailed.length})</summary>
          <p className="mt-2 text-[#526d65]">Payment, account and safety updates are important, so these can’t be turned off.</p>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-[#526d65]">
            {alwaysEmailed.map((item) => (
              <li key={item.type}>{item.title}</li>
            ))}
          </ul>
        </details>
      )}
    </section>
  )
}
