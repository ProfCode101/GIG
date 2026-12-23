import type { EscrowStep, Faq, FaqGroup, InfoPoint, QuickLink } from './types'

// ---------- How escrow works ----------

export const escrowSteps: EscrowStep[] = [
  {
    icon: 'post',
    actor: 'Client',
    title: 'Post the gig',
    description: 'Describe the job, choose a category and location, and set a fixed budget between ৳100 and ৳1,00,000.',
  },
  {
    icon: 'shield',
    actor: 'Client',
    title: 'Fund escrow',
    description: 'Pay the budget through shurjoPay. GIG holds it in escrow. Nobody receives it yet.',
  },
  {
    icon: 'match',
    actor: 'Client',
    title: 'Hire a verified worker',
    description: 'Compare applications from ID-verified workers and hire one. The other applications close automatically.',
  },
  {
    icon: 'clock',
    actor: 'Worker',
    title: 'Start the work',
    description: 'The hired worker has 2 days to mark the job as started. The delivery deadline counts from that moment.',
  },
  {
    icon: 'check',
    actor: 'Worker',
    title: 'Mark it complete',
    description: 'When the work is finished, the worker submits it for approval with a short note.',
  },
  {
    icon: 'release',
    actor: 'Client',
    title: 'Approve and release',
    description: 'Only your approval releases the money. The worker receives the agreed price minus GIG’s 10% commission.',
  },
]

export const escrowExample = {
  budget: 1000,
  gatewayChargeRate: 0.02,
  commissionRate: 0.1,
}

export const escrowProtections: InfoPoint[] = [
  {
    icon: 'refund',
    title: 'Changed your mind before work starts?',
    description: 'You can cancel a posted, funded or assigned job and the budget held in escrow is refunded to you.',
  },
  {
    icon: 'lock',
    title: 'No release without approval',
    description: 'Payment is never released automatically. Completed work waits for the client to approve it.',
  },
  {
    icon: 'flag',
    title: 'Something went wrong?',
    description: 'If the work is not what was agreed, raise it with GIG before approving, and our team reviews both sides.',
  },
]

export const escrowFaqs: Faq[] = [
  {
    question: 'When am I charged?',
    answer:
      'When you fund the job. You pay the budget plus a 2% payment-processing charge, and the budget stays in escrow until you approve the work or cancel the job.',
  },
  {
    question: 'Who pays the 10% commission?',
    answer: 'The worker. It is deducted from the agreed price when the client releases the payment, so clients pay only the budget and the processing charge.',
  },
  {
    question: 'What happens if the worker never starts?',
    answer: 'A hired worker must start within 2 days. After that deadline they can no longer start, and you can cancel the job to get the escrow refunded.',
  },
  {
    question: 'Can the hired price be higher than my budget?',
    answer: 'No. GIG only lets you hire an application whose price fits within the money already held in escrow.',
  },
]

// ---------- Trust & safety ----------

export const verificationSteps: InfoPoint[] = [
  {
    icon: 'chat',
    title: 'Email confirmed',
    description: 'Every account confirms its email with a one-time code before it becomes active.',
  },
  {
    icon: 'id',
    title: 'National ID checked',
    description: 'Members upload their Bangladeshi NID. Details are read from the card and stored encrypted.',
  },
  {
    icon: 'match',
    title: 'Live face check',
    description: 'A short live selfie is matched against the NID photo, so the person behind the profile is real.',
  },
]

export const safetyPromises: InfoPoint[] = [
  {
    icon: 'lock',
    title: 'Your details stay private',
    description: 'Exact addresses and phone numbers are shared only between a client and the worker they hire.',
  },
  {
    icon: 'shield',
    title: 'Money held safely',
    description: 'Every job is paid upfront into escrow and released only when the client approves the work.',
  },
  {
    icon: 'flag',
    title: 'Job posts are screened',
    description: 'New gigs are checked automatically, and requests for illegal, harmful or deceptive work are removed.',
  },
  {
    icon: 'star',
    title: 'Honest reviews',
    description: 'Clients and workers review each other after a job. Neither sees the other’s review until both are in, or 14 days pass.',
  },
]

export const safetyTips: string[] = [
  'Keep payments on GIG. Never pay or accept money outside escrow.',
  'Keep conversations on GIG so there is a record if something goes wrong.',
  'Never share passwords, one-time codes or bank PINs. GIG staff will never ask for them.',
  'Check a worker’s verification badge and reviews before you hire.',
  'Report a job or a member that asks you to break these rules.',
]

// ---------- Help center ----------

export const helpLinks: QuickLink[] = [
  {
    icon: 'release',
    title: 'How escrow works',
    description: 'Funding, approving and refunds, step by step.',
    to: '/how-escrow-works',
  },
  {
    icon: 'shield',
    title: 'Trust & safety',
    description: 'Verification, privacy and staying safe on GIG.',
    to: '/trust-and-safety',
  },
  {
    icon: 'id',
    title: 'Get verified',
    description: 'Confirm your email, NID and a live face check.',
    to: '/verification',
  },
  {
    icon: 'post',
    title: 'Post a gig',
    description: 'Describe the job and set your budget.',
    to: '/tasks/new',
  },
]

export const helpTopics: FaqGroup[] = [
  {
    id: 'getting-started',
    title: 'Getting started',
    faqs: [
      {
        question: 'Is GIG free to join?',
        answer: 'Yes. Creating an account and posting a gig are free. Clients pay only when they fund a job, and workers pay a 10% commission on what they earn.',
      },
      {
        question: 'Can I be both a client and a worker?',
        answer: 'Each account joins as either a client or a worker when it registers. Use a separate account for the other role.',
      },
      {
        question: 'I didn’t receive my verification code.',
        answer: 'Check your spam folder and that the email address is spelled correctly. You can request a new code after 60 seconds, up to 5 times a day.',
      },
    ],
  },
  {
    id: 'clients',
    title: 'For clients',
    faqs: [
      {
        question: 'How do I hire someone?',
        answer: 'Post a gig and fund escrow. Verified workers then apply with a price and delivery time, and you hire the application you like best.',
      },
      {
        question: 'Can I cancel a job?',
        answer: 'Yes, until the worker starts. Cancelling a funded or assigned job refunds the budget held in escrow.',
      },
      {
        question: 'Why was my job post rejected?',
        answer: 'Posts are screened for illegal, harmful or deceptive requests. If a post is rejected, cancel it to have its budget refunded.',
      },
    ],
  },
  {
    id: 'workers',
    title: 'For workers',
    faqs: [
      {
        question: 'Why do I need to verify my identity?',
        answer: 'Clients hire only verified workers. Verification lets you browse open gigs and apply for them.',
      },
      {
        question: 'Can I withdraw an application?',
        answer: 'Yes, as long as the client has not hired anyone yet. Open My applications and withdraw it.',
      },
      {
        question: 'When do I get paid?',
        answer: 'When the client approves your completed work. You receive the agreed price minus GIG’s 10% commission.',
      },
    ],
  },
  {
    id: 'account',
    title: 'Account & security',
    faqs: [
      {
        question: 'I forgot my password.',
        answer: 'Choose “Forgot password” on the log-in page. We email you a code, and you can set a new password once it is confirmed.',
      },
      {
        question: 'My account is locked.',
        answer: 'After 5 wrong passwords in a row, log-in is paused for 15 minutes. Wait, then try again or reset your password.',
      },
    ],
  },
]
