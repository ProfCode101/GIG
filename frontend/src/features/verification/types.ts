export type NationalIdDraft = {
  country: string
  name: string
  front: File | null
  back: File | null
}

export type VerificationStatus = 'pending' | 'verified'
