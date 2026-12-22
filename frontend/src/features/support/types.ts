import type { IconName } from '../../shared/components/LandingIcon'

export type InfoPoint = {
  icon: IconName
  title: string
  description: string
}

export type EscrowStep = InfoPoint & {
  /** Who acts at this step. */
  actor: 'Client' | 'Worker'
}

export type Faq = {
  question: string
  answer: string
}

export type FaqGroup = {
  id: string
  title: string
  faqs: Faq[]
}

export type QuickLink = InfoPoint & {
  to: string
}
