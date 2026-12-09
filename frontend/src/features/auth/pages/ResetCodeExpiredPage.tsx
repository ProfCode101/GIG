import { NewCodeRequired } from '../components/NewCodeRequired'

export function ResetCodeExpiredPage() {
  return (
    <NewCodeRequired
      icon="clock"
      title="Reset code has expired"
      reason="For your security, reset codes only work for 10 minutes."
    />
  )
}
