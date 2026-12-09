import { stats } from '../content'

export function StatsBar() {
  return (
    <section aria-label="GIG in numbers" className="border-y border-[#d7e2de] bg-white">
      <dl className="mx-auto grid w-full max-w-[1440px] grid-cols-2 gap-y-8 px-5 py-10 sm:px-10 lg:grid-cols-4 xl:px-20">
        {stats.map(({ value, label }) => (
          <div key={label} className="flex flex-col-reverse px-2 text-center lg:border-l lg:border-[#d7e2de] lg:first:border-l-0">
            <dt className="mt-1 text-xs text-[#526d65] sm:text-sm">{label}</dt>
            <dd className="text-2xl font-semibold tracking-tight sm:text-3xl">{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}
