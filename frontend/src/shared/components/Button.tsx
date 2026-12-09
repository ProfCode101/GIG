import type { ComponentProps } from 'react'

const base =
  'inline-flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-xl px-5 py-3 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-65 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#137a59]'

const buttonVariants = {
  primary: `${base} bg-[#2bad80] text-[#032f26] hover:bg-[#239f76]`,
  secondary: `${base} border border-[#d7e2de] bg-white hover:bg-[#e6f6f1]`,
}

type ButtonProps = ComponentProps<'button'> & {
  variant?: keyof typeof buttonVariants
}

export function Button({ variant = 'primary', className = '', type = 'button', ...props }: ButtonProps) {
  return <button type={type} className={`${buttonVariants[variant]} ${className}`} {...props} />
}
