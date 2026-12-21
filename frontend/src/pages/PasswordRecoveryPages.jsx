import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { AuthLayout } from '../layouts/AuthLayout'
import { Link } from '../components/Link'
import { Icon } from '../components/marketplace/Icon'
import { FormField } from '../components/ui/FormField'
import { FormNotice } from '../components/ui/FormNotice'
import { Input } from '../components/ui/Input'
import { PasswordInput } from '../components/ui/PasswordInput'
import { Button } from '../components/ui/Button'
import { useAuthForm } from '../features/auth/useAuthForm'
import {
  submitRecovery,
  validateReset,
} from '../features/auth/passwordRecovery'
import { validateEmail } from '../features/auth/validation'

function RecoveryLayout({ title, intro, inbox, children }) {
  const heading = useRef(null)
  useEffect(() => {
    heading.current?.focus({ preventScroll: true })
  }, [title])
  return (
    <AuthLayout titleId="recovery-title">
      <title>{title + ' · DryLeaf'}</title>
      <div className="dl-recovery">
        {inbox && (
          <span className="dl-inbox-icon">
            <Icon name="mail" size={32} />
          </span>
        )}
        <h1 ref={heading} tabIndex={-1} id="recovery-title">
          {title}
        </h1>
        <p className="dl-intro">{intro}</p>
        {children}
        {!inbox && (
          <p className="dl-account-switch">
            <Link href="/login">Back to login</Link>
          </p>
        )}
      </div>
    </AuthLayout>
  )
}

export function ForgotPasswordPage() {
  const [accepted, setAccepted] = useState(false)
  const [seconds, setSeconds] = useState(0)
  const {
    id: formId,
    values,
    errors,
    notice,
    isSubmitting,
    formRef,
    updateField,
    submit,
  } = useAuthForm({
    initialValues: { email: '' },
    validate: ({ email }) => validateEmail(email),
    async onSubmit({ email }) {
      try {
        await submitRecovery('forgot-password', { email: email.trim() })
        setAccepted(true)
        setSeconds(60)
      } catch (error) {
        if (error.retryAfter) setSeconds(error.retryAfter)
        throw error
      }
    },
  })
  useEffect(() => {
    if (!seconds) return
    const timer = setTimeout(() => setSeconds(seconds - 1), 1000)
    return () => clearTimeout(timer)
  }, [seconds])
  if (accepted)
    return (
      <RecoveryLayout
        inbox
        title="Check your email"
        intro="If an account exists for that email, a password reset link will be sent to your inbox."
      >
        <div className="flex flex-col gap-5">
          <p className="text-text-secondary">
            Check your spam or junk folder too. Your link will be valid for 15
            minutes.
          </p>
          <Link className="dl-recovery-primary" href="/login">
            Back to login
          </Link>
          <div className="dl-recovery-actions">
            <button
              type="button"
              className="dl-recovery-link"
              disabled={isSubmitting || seconds > 0}
              onClick={submit}
            >
              {isSubmitting
                ? 'Sending…'
                : seconds
                  ? `Resend in ${seconds}s`
                  : 'Resend link'}
            </button>
            <button
              type="button"
              className="dl-recovery-link"
              disabled={isSubmitting}
              onClick={() => {
                setAccepted(false)
                setSeconds(0)
                updateField('email', values.email)
              }}
            >
              Change email
            </button>
          </div>
          <FormNotice>{notice}</FormNotice>
        </div>
      </RecoveryLayout>
    )
  const id = formId + '-email'
  return (
    <RecoveryLayout
      title="Forgot your password?"
      intro="Enter your email address and we’ll send you a link to reset your password."
    >
      <form
        ref={formRef}
        noValidate
        className="flex flex-col gap-5"
        onSubmit={submit}
      >
        <FormField id={id} label="Email address" error={errors.email} liveError>
          <Input
            id={id}
            type="email"
            name="email"
            autoComplete="email"
            autoCapitalize="none"
            required
            spellCheck={false}
            placeholder="you@example.com"
            value={values.email}
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? id + '-error' : undefined}
            disabled={isSubmitting}
            onChange={(event) => updateField('email', event.target.value)}
          />
        </FormField>
        <Button
          type="submit"
          disabled={seconds > 0}
          isLoading={isSubmitting}
          loadingLabel="Sending…"
        >
          {seconds ? `Try again in ${seconds}s` : 'Send reset link'}
        </Button>
        <FormNotice>{notice}</FormNotice>
      </form>
    </RecoveryLayout>
  )
}

function fragmentToken() {
  const values = new URLSearchParams(window.location.hash.slice(1)).getAll(
    'token',
  )
  return values.length === 1 && /^[A-Za-z0-9_-]{43}$/.test(values[0])
    ? values[0]
    : null
}

export function ResetPasswordPage({ onSuccess }) {
  // Keep the initializer pure during React's development double render.
  const [token, setToken] = useState(fragmentToken)
  const [revision, setRevision] = useState(0)
  useLayoutEffect(() => {
    window.history.replaceState(null, '', '/reset-password')
    function newLink() {
      if (!window.location.hash.startsWith('#token=')) return
      setToken(fragmentToken())
      setRevision((previous) => previous + 1)
      window.history.replaceState(null, '', '/reset-password')
    }
    window.addEventListener('hashchange', newLink)
    return () => window.removeEventListener('hashchange', newLink)
  }, [])
  if (!token)
    return (
      <RecoveryLayout
        title="This link is no longer available"
        intro="Your password reset link is invalid or has expired. Request a new link to continue."
      >
        <Link className="dl-recovery-primary" href="/forgot-password">
          Request a new link
        </Link>
      </RecoveryLayout>
    )
  return (
    <ResetForm
      key={revision}
      token={token}
      onSuccess={onSuccess}
      onInvalid={() => setToken(null)}
    />
  )
}

function ResetForm({ token, onSuccess, onInvalid }) {
  const {
    id: formId,
    values,
    errors,
    notice,
    isSubmitting,
    formRef,
    updateField,
    submit,
  } = useAuthForm({
    initialValues: { new_password: '', confirm_password: '' },
    validate: validateReset,
    async onSubmit(passwords) {
      const updated = await submitRecovery('reset-password', {
        token,
        ...passwords,
      })
      if (updated) onSuccess()
      else onInvalid()
    },
  })
  const mismatch =
    values.confirm_password && values.confirm_password !== values.new_password
  return (
    <RecoveryLayout
      title="Create a new password"
      intro="Choose a strong password for your DryLeaf account."
    >
      <form
        ref={formRef}
        noValidate
        className="flex flex-col gap-5"
        onSubmit={submit}
      >
        {['new_password', 'confirm_password'].map((field, index) => {
          const label = index ? 'Confirm new password' : 'New password'
          const id = formId + '-' + field
          const error =
            index && values.confirm_password
              ? mismatch
                ? 'Passwords do not match.'
                : undefined
              : errors[field]
          return (
            <FormField
              key={field}
              id={id}
              label={label}
              error={error}
              liveError
              hint={
                !index
                  ? 'Use 8–128 characters. Try a long, unique phrase with spaces.'
                  : undefined
              }
            >
              <PasswordInput
                id={id}
                name={field}
                toggleLabel={index ? 'confirmation password' : 'new password'}
                required
                autoComplete="new-password"
                value={values[field]}
                onChange={(event) => updateField(field, event.target.value)}
                disabled={isSubmitting}
                aria-invalid={Boolean(error)}
                aria-describedby={id + '-error'}
              />
            </FormField>
          )
        })}
        <Button type="submit" isLoading={isSubmitting} loadingLabel="Updating…">
          Reset password
        </Button>
        <FormNotice>{notice}</FormNotice>
      </form>
    </RecoveryLayout>
  )
}
