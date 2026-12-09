import { maxCodeAttempts } from '../api'
import { NewCodeRequired } from '../components/NewCodeRequired'

export function TooManyAttemptsPage() {
  return (
    <NewCodeRequired
      icon="lock"
      title="Too many incorrect attempts"
      reason={`That code was entered incorrectly ${maxCodeAttempts} times, so we’ve locked it to keep your account safe.`}
    />
  )
}
