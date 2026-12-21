/**
 * @param {{email: string, password: string}} credentials
 * @returns {{email?: string, password?: string}}
 */
export function validateLogin({ email, password }) {
  const errors = validateEmail(email)
  // Login accepts existing passwords without imposing registration rules.
  if (!password) errors.password = 'Enter your password.'
  return errors
}

export function validateEmail(email) {
  const errors = {}

  if (!email.trim()) {
    errors.email = 'Enter your email address.'
  } else if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
    errors.email = 'Enter a valid email address, such as you@example.com.'
  }

  return errors
}

export function passwordError(password) {
  const count = Array.from(password).length
  if (count < 8 || count > 128) return 'Use between 8 and 128 characters.'
}

/**
 * @param {{fullName: string, email: string, password: string}} details
 * @returns {{fullName?: string, email?: string, password?: string}}
 */
export function validateRegistration({
  fullName,
  email,
  password,
  role = 'buyer',
}) {
  const errors = {}
  if (!fullName.trim()) errors.fullName = 'Enter your full name.'
  if (fullName.trim().length > 100)
    errors.fullName = 'Use at most 100 characters.'
  Object.assign(errors, validateLogin({ email, password }))
  if (password && passwordError(password))
    errors.password = passwordError(password)
  if (!['buyer', 'seller'].includes(role))
    errors.role = 'Choose buyer or seller.'
  return errors
}
