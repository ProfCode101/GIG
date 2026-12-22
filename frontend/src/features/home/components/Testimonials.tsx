import { testimonials } from '../content'
import { LandingIcon } from '../../../shared/components/LandingIcon'
import { LandingSection, SectionHeading } from '../../../shared/components/LandingSection'

export function Testimonials() {
  return (
    <LandingSection labelledBy="testimonials-title" className="bg-[#baf3e9]">
      <SectionHeading id="testimonials-title" title="Good people. Great things made." centered />
      <ul className="mt-10 grid gap-5 lg:grid-cols-3">
        {testimonials.map(({ quote, name, role }) => (
          <li key={name}>
            <figure className="flex h-full flex-col rounded-2xl bg-white p-6">
              <div className="flex gap-0.5 text-[#e0a526]" role="img" aria-label="Rated 5 out of 5">
                {Array.from({ length: 5 }, (_, i) => (
                  <LandingIcon key={i} name="star" filled className="size-4" />
                ))}
              </div>
              <blockquote className="mt-4 flex-1 text-[15px] leading-relaxed">“{quote}”</blockquote>
              <figcaption className="mt-6 flex items-center gap-3 border-t border-[#d7e2de] pt-4">
                <span className="grid size-9 place-items-center rounded-full bg-[#03332b] text-xs font-semibold text-white">
                  {name.charAt(0)}
                </span>
                <span>
                  <span className="block text-sm font-semibold">{name}</span>
                  <span className="block text-xs text-[#526d65]">{role}</span>
                </span>
              </figcaption>
            </figure>
          </li>
        ))}
      </ul>
    </LandingSection>
  )
}
