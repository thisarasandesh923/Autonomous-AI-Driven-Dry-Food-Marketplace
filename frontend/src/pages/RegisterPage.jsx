import { RegisterForm } from '../features/auth/RegisterForm'
import { AuthLayout } from '../layouts/AuthLayout'
import { Link } from '../components/Link'
import { authHref } from '../app/navigation'
export function RegisterPage({ onRegister, initialRole, returnTo }) {
  return (
    <AuthLayout
      titleId="register-title"
      skipLinkLabel="Skip to registration"
      returnTo={returnTo}
    >
      <title>Create an account · DryLeaf</title>
      <h1 id="register-title">Create an account</h1>
      <p className="dl-intro">
        Choose how you’ll use DryLeaf. After registration, sign in with your
        email and password.
      </p>
      <RegisterForm initialRole={initialRole} onRegister={onRegister} />
      <p className="dl-account-switch">
        Already have an account?{' '}
        <Link href={authHref('/login', returnTo)}>Log in</Link>
      </p>
    </AuthLayout>
  )
}
