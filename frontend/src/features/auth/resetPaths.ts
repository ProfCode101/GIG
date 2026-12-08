const base = '/auth/forgot-password'

export const resetPaths = {
  request: base,
  verify: `${base}/verify`,
  newPassword: `${base}/new-password`,
  done: `${base}/done`,
  expired: `${base}/expired`,
  tooManyAttempts: `${base}/too-many-attempts`,
  login: '/auth',
  signup: '/auth',
}
