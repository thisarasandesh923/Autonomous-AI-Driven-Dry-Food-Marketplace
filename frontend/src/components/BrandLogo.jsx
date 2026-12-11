import { Icon } from './marketplace/Icon'
export function BrandLogo({ href = '/' }) {
  return (
    <a className="dryleaf-brand" href={href} aria-label="DryLeaf home">
      <Icon name="leaf" size={30} />
      DryLeaf
    </a>
  )
}
