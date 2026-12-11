import ingredients from '../assets/island-ingredients.png'
import { SiteHeader } from '../layouts/SiteHeader'
import { useEffect } from 'react'
import { useLocation } from '../app/navigation'
import { BrandLogo } from '../components/BrandLogo'
import { Link } from '../components/Link'
import { demoEnabled } from '../config/dataMode'

const categories = [
  ['Dried fruits', 'Mango, banana & pineapple', 'Dried fruits'],
  ['Spices', 'Cinnamon, pepper & cardamom', 'Spices', 'Spices & spice mixes'],
  ['Nuts & seeds', 'Cashews, sesame & more', 'Nuts and seeds'],
  [
    'Dried vegetables',
    'Roots, greens & herbs',
    'Dried vegetables',
    'Vegetables & herbs',
  ],
]
export function HomePage() {
  const location = useLocation()
  useEffect(() => {
    if (location === '/#how-it-works')
      document.getElementById('how-it-works')?.scrollIntoView()
  }, [location])
  return (
    <div className="dl-home">
      <title>DryLeaf · Dry food marketplace</title>
      <a className="market-skip" href="#home-main">
        Skip to content
      </a>
      <SiteHeader />
      <main id="home-main" tabIndex={-1}>
        <section className="dl-hero dl-width">
          <div className="dl-hero-copy">
            <p className="dl-kicker">Sri Lankan dry food marketplace</p>
            <h1>
              Discover the <br />
              <em>island pantry.</em>
            </h1>
            <p>
              Shop dried fruits, fragrant spices, nuts and seeds from
              independent sellers, all in one place.
            </p>
            <div className="dl-actions">
              <Link className="dl-button" href="/products">
                Explore products <span aria-hidden="true">↗</span>
              </Link>
              <Link className="dl-text-link" href="/register?role=seller">
                Become a seller <span aria-hidden="true">→</span>
              </Link>
            </div>
          </div>
          <figure className="dl-hero-photo">
            <img
              src={ingredients}
              alt="Dried mango, cinnamon, rice and coconut arranged on linen."
              width="1200"
              height="896"
              fetchPriority="high"
            />
          </figure>
        </section>
        <section
          className="dl-categories dl-width"
          aria-labelledby="category-heading"
        >
          <h2 id="category-heading">Shop by category</h2>
          <div className="dl-category-grid">
            {categories.map(([name, examples, value, demoValue]) => (
              <Link
                key={name}
                href={`/products?category=${encodeURIComponent(demoEnabled && demoValue ? demoValue : value)}`}
                className="dl-category"
              >
                <span className="dl-category-name">
                  {name} <span aria-hidden="true">↗</span>
                </span>
                <small>{examples}</small>
              </Link>
            ))}
          </div>
        </section>
        <section
          className="dl-how"
          id="how-it-works"
          aria-labelledby="how-heading"
        >
          <div className="dl-width">
            <h2 id="how-heading">How DryLeaf works</h2>
            <div className="dl-journeys">
              <article>
                <h3>For buyers</h3>
                <ol>
                  <li>Create a buyer account and sign in.</li>
                  <li>
                    Explore products, choose a pack and add it to your cart.
                  </li>
                  <li>
                    Complete checkout with simulated payment, then track your
                    purchases in My orders.
                  </li>
                </ol>
                <Link className="dl-text-link" href="/register?role=buyer">
                  Join as buyer <span aria-hidden="true">→</span>
                </Link>
              </article>
              <article id="sell">
                <h3>For sellers</h3>
                <p>
                  Bring your dry foods to shoppers and manage your listings and
                  incoming orders in Seller Center.
                </p>
                <ol>
                  <li>Create a seller account and sign in to Seller Center.</li>
                  <li>List your products with prices, pack sizes and stock.</li>
                  <li>
                    Receive orders and manage each fulfillment through delivery.
                  </li>
                </ol>
                <Link className="dl-text-link" href="/register?role=seller">
                  Become a seller <span aria-hidden="true">→</span>
                </Link>
              </article>
            </div>
          </div>
        </section>
      </main>
      <footer className="dl-footer">
        <div className="dl-width">
          <BrandLogo />
          <nav aria-label="Footer">
            <a href="#how-it-works">How it works</a>
            <Link href="/products">Shop products</Link>
            <Link href="/login">Sign in</Link>
          </nav>
        </div>
      </footer>
    </div>
  )
}
