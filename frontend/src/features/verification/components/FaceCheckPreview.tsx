export function FaceCheckPreview() {
  return (
    <figure className="relative mt-5 grid h-[clamp(15rem,28vw,23.75rem)] place-items-center overflow-hidden rounded-2xl bg-[#141817] px-4 pt-8 pb-14">
      <span className="absolute top-4 left-4 inline-flex items-center gap-1.5 rounded-full bg-[#baf3e9] px-2.5 py-1.5 text-[11px] leading-none font-semibold uppercase">
        <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="size-3.5">
          <rect x="3" y="6" width="12" height="12" rx="2" />
          <path d="m15 10 6-3v10l-6-3" />
        </svg>
        Camera off
      </span>
      <div aria-hidden="true" className="aspect-[4/5] h-full max-h-[288px] rounded-[50%] border-2 border-[#35ccc2]" />
      <figcaption className="absolute inset-x-4 bottom-4 rounded-xl bg-[#03332b] px-4 py-3 text-center text-xs text-white sm:text-sm">
        Position your face inside the oval
      </figcaption>
    </figure>
  )
}
