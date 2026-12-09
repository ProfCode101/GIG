import { AuthIcon } from './AuthIcon'

export function AuthShowcase() {
  return (
    <aside aria-label="Why GIG" className="rounded-2xl bg-[#baf3e9] p-6 sm:p-8">
      <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-2.5 py-1.5 text-[11px] leading-tight font-semibold uppercase">
        <AuthIcon name="shieldCheck" className="size-3.5 text-[#2bad80]" />
        Good work. Safer payments.
      </span>

      <p className="mt-6 text-4xl leading-[1.15] font-semibold tracking-tight sm:text-[44px]">
        Your next great collaboration starts here.
      </p>
      <p className="mt-6 text-[15px] leading-relaxed text-[#2f4d45]">
        Find your people. Do your best work. Let escrow take care of the payment.
      </p>

      <figure className="mt-6 rounded-2xl bg-white p-5">
        <figcaption className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-full bg-[#baf3e9] text-xs font-semibold">AM</span>
          <span>
            <span className="flex items-center gap-1 text-sm font-semibold">
              Alex Morgan
              <AuthIcon name="check" className="size-3.5 text-[#2bad80]" />
              <span className="sr-only">(verified)</span>
            </span>
            <span className="block text-xs text-[#526d65]">Brand designer · 4.9 (48 reviews)</span>
          </span>
        </figcaption>
        <blockquote className="mt-4 text-[15px] leading-relaxed">
          “Knowing the budget was secured let me focus on what I do best: thoughtful design.”
        </blockquote>
        <dl className="mt-4 flex gap-10 border-t border-[#d7e2de] pt-4">
          <div className="flex flex-col-reverse">
            <dt className="text-xs text-[#526d65]">verified professionals</dt>
            <dd className="text-2xl font-semibold">12k+</dd>
          </div>
          <div className="flex flex-col-reverse">
            <dt className="text-xs text-[#526d65]">community rating</dt>
            <dd className="text-2xl font-semibold">4.9/5</dd>
          </div>
        </dl>
      </figure>

      <p className="mt-6 flex items-center gap-2 text-xs text-[#2f4d45]">
        <AuthIcon name="lock" className="size-3.5" />
        Private by design. Protected at every step.
      </p>
    </aside>
  )
}
