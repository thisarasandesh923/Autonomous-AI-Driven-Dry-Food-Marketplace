import { LoginForm } from '../features/auth/LoginForm'
import { AuthLayout } from '../layouts/AuthLayout'
import { Link } from '../components/Link'
export function LoginPage({
  onLogin,
  registrationHref = '/register',
  registered,
  returnTo,
}) {
  return (
    <AuthLayout
      titleId="login-title"
      skipLinkLabel="Skip to login"
      returnTo={returnTo}
    >
      <title>Log in · DryLeaf</title>
      <h1 id="login-title">Welcome back</h1>
      <p className="dl-intro">
        {returnTo
          ? 'Sign in to continue to your buyer destination.'
          : 'Sign in to shop, track your purchases or manage your seller listings.'}
      </p>
      {registered && (
        <p role="status" className="dl-success">
          Account created. Please log in.
        </p>
      )}
      <LoginForm onLogin={onLogin} />
      <p className="dl-account-switch">
        New to DryLeaf? <Link href={registrationHref}>Create an account</Link>
      </p>
    </AuthLayout>
  )
}
