import { api, ApiError } from '../../api/client'
import { passwordError } from './validation'

export const recoveryEnabled =
  import.meta.env.VITE_PASSWORD_RECOVERY_ENABLED === 'true'

export function validateReset({ new_password, confirm_password }) {
  const errors = {}
  const problem = passwordError(new_password)
  if (problem) errors.new_password = problem
  if (!confirm_password) errors.confirm_password = 'Confirm your new password.'
  else if (new_password !== confirm_password)
    errors.confirm_password = 'Passwords do not match.'
  return errors
}

export async function submitRecovery(path, body) {
  try {
    const result = await api.post('/auth/' + path, body)
    if (!result?.message) throw new Error()
  } catch (error) {
    if (error.status === 400 && path === 'reset-password') return false
    if (error.status === 429) {
      const retry = error.retryAfter
        ? `Try again in ${error.retryAfter} seconds.`
        : 'Try again later.'
      throw new ApiError(
        429,
        `Too many requests. ${retry}`,
        {},
        error.retryAfter,
      )
    }
    if (error.status === 422)
      throw new ApiError(422, 'Please check your entries and try again.')
    if (error.status === 0)
      throw new ApiError(
        0,
        'Unable to reach DryLeaf. Check your connection and try again.',
      )
    throw new ApiError(
      503,
      'Password recovery is temporarily unavailable. Please try again later.',
    )
  }
  return true
}
