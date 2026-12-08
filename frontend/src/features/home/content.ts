import type { Category, ProtectionPoint, Stat, Step, Testimonial } from './types'

export const stats: Stat[] = [
  { value: '12,000+', label: 'Verified gig workers' },
  { value: '৳4,60,00,000', label: 'Paid out safely through escrow' },
  { value: '4.9/5', label: 'Average client rating' },
  { value: '98%', label: 'Jobs completed on time' },
]

export const steps: Step[] = [
  {
    icon: 'post',
    title: 'Post',
    description: 'Describe what you need, set a budget and a deadline. It takes about two minutes.',
  },
  {
    icon: 'shield',
    title: 'Fund Escrow',
    description: 'Your payment is held securely. Nobody gets paid until the work is done.',
  },
  {
    icon: 'match',
    title: 'Match',
    description: 'Compare offers from ID-verified workers with real reviews, then hire the right one.',
  },
  {
    icon: 'release',
    title: 'Release',
    description: 'Approve the finished work and release the payment. Not happy? Open a dispute.',
  },
]

export const categories: Category[] = [
  { icon: 'book', title: 'Tutoring & Homework Help', description: 'Exam prep, assignments and one-on-one lessons.', to: '/tasks' },
  { icon: 'truck', title: 'Moving & Deliveries', description: 'Shifting homes, pickups and same-day drop-offs.', to: '/tasks' },
  { icon: 'wrench', title: 'Home Repair & Maintenance', description: 'Plumbing, electrical work and quick fixes.', to: '/tasks' },
  { icon: 'sparkle', title: 'Cleaning & Household Help', description: 'Deep cleans, laundry and help around the house.', to: '/tasks' },
  { icon: 'palette', title: 'Graphic Design & Social Media', description: 'Logos, posts, banners and brand kits.', to: '/tasks' },
  { icon: 'code', title: 'Web, App & IT Support', description: 'Websites, bug fixes and device setup.', to: '/tasks' },
  { icon: 'camera', title: 'Photography & Videography', description: 'Events, products, portraits and editing.', to: '/tasks' },
  { icon: 'party', title: 'Event Help & Decoration', description: 'Planning, decor, catering help and staffing.', to: '/tasks' },
  { icon: 'music', title: 'Music & Lessons', description: 'Instrument lessons, recording and live performance.', to: '/tasks' },
  { icon: 'pen', title: 'Writing, Translation, Data Entry', description: 'Content writing, translation and typing work.', to: '/tasks' },
]

export const protectionPoints: ProtectionPoint[] = [
  {
    icon: 'id',
    title: 'Every profile, verified',
    description: 'Workers confirm their email, national ID and a live face check before taking jobs.',
  },
  {
    icon: 'shield',
    title: 'Your money stays protected',
    description: 'Payments sit in escrow and are released only when you approve the work.',
  },
  {
    icon: 'chat',
    title: 'A fair process when things go wrong',
    description: 'Raise a dispute and our team reviews the evidence from both sides.',
  },
]

export const testimonials: Testimonial[] = [
  {
    quote: 'I found a physics tutor for my son within a day. Knowing she was ID-verified made the decision easy.',
    name: 'Farzana R.',
    role: 'Parent, Dhaka',
  },
  {
    quote: 'Escrow changed everything for me. I start work knowing the money is already there.',
    name: 'Tanvir H.',
    role: 'Graphic designer',
  },
  {
    quote: 'Our office move was done in one evening. I paid only after every box was in place.',
    name: 'Mehedi K.',
    role: 'Small business owner',
  },
]
