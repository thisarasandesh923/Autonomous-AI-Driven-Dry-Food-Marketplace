import islandIngredients from '../assets/island-ingredients.png'
import { SiteHeader } from './SiteHeader'
export function AuthLayout({
  children,
  titleId,
  skipLinkLabel = 'Skip to main content',
  returnTo,
}) {
  return (
    <>
      <a className="market-skip" href="#main-content">
        {skipLinkLabel}
      </a>
      <SiteHeader returnTo={returnTo} />
      <main id="main-content" tabIndex={-1} className="dl-auth dl-width">
        <section aria-labelledby={titleId} className="dl-auth-form">
          {children}
        </section>
        <aside
          className="dl-auth-photo"
          aria-label="Sri Lankan pantry ingredients"
        >
          <img
            src={islandIngredients}
            alt="Dried mango, cinnamon, spices and coconut arranged on linen."
            width="1200"
            height="896"
          />
        </aside>
      </main>
    </>
  )
}
