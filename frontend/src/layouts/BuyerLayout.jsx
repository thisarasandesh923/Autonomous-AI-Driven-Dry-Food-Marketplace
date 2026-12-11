import { Link } from '../components/Link'
import { SiteHeader } from './SiteHeader'
import { BrandLogo } from '../components/BrandLogo'
import { demoEnabled } from '../config/dataMode'
import { DemoBanner } from '../components/marketplace/DemoBanner'
export function BuyerLayout({ children }) {
  return (
    <div className="marketplace">
      <a className="market-skip" href="#market-main">
        Skip to content
      </a>
      <SiteHeader />
      {demoEnabled && <DemoBanner />}
      <main id="market-main" className="market-container market-main">
        {children}
      </main>
      <footer className="dl-footer">
        <div className="dl-width">
          <BrandLogo />
          <Link href="/products">Shop products</Link>
        </div>
      </footer>
    </div>
  )
}
