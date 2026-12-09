type AvatarProps = {
  name: string
  photoUrl: string | null
  className?: string
}

function initials(name: string) {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part.charAt(0).toUpperCase())
    .join('')
}

export function Avatar({ name, photoUrl, className = 'size-24 text-2xl' }: AvatarProps) {
  if (photoUrl) {
    return <img src={photoUrl} alt="" className={`shrink-0 rounded-full object-cover ${className}`} />
  }

  return (
    <span aria-hidden="true" className={`grid shrink-0 place-items-center rounded-full bg-[#baf3e9] font-semibold ${className}`}>
      {initials(name) || '?'}
    </span>
  )
}
