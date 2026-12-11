import { SiteHeader } from '../layouts/SiteHeader'
import { Link } from '../components/Link'
import { useAuth, dashboardPath } from '../features/auth/AuthContext'
export function NotFoundPage() {
  const { user } = useAuth()
  return (
    <>
      <SiteHeader />
      <main className="dl-width dl-missing">
        <title>Page not found · DryLeaf</title>
        <h1>That page isn’t in the pantry.</h1>
        <p>The address may have changed.</p>
        <Link
          className="dl-button"
          href={user ? dashboardPath(user.role) : '/'}
        >
          {user?.role === 'seller'
            ? 'Back to Seller Center'
            : user
              ? 'Back to buyer overview'
              : 'Back to home'}
        </Link>
      </main>
    </>
  )
}
