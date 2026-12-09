export type IconName =
  | 'post'
  | 'shield'
  | 'match'
  | 'release'
  | 'book'
  | 'truck'
  | 'wrench'
  | 'sparkle'
  | 'palette'
  | 'code'
  | 'camera'
  | 'party'
  | 'music'
  | 'pen'
  | 'check'
  | 'id'
  | 'chat'
  | 'arrow'
  | 'star'

export type Stat = {
  value: string
  label: string
}

export type Step = {
  icon: IconName
  title: string
  description: string
}

export type Category = {
  icon: IconName
  title: string
  description: string
  to: string
}

export type ProtectionPoint = {
  icon: IconName
  title: string
  description: string
}

export type Testimonial = {
  quote: string
  name: string
  role: string
}
