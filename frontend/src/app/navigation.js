import { useSyncExternalStore } from 'react'

const event = 'pantry:navigate'
const snapshot = () =>
  window.location.pathname + window.location.search + window.location.hash
function subscribe(callback) {
  window.addEventListener('popstate', callback)
  window.addEventListener('hashchange', callback)
  window.addEventListener(event, callback)
  return () => {
    window.removeEventListener('popstate', callback)
    window.removeEventListener('hashchange', callback)
    window.removeEventListener(event, callback)
  }
}
export const useLocation = () => useSyncExternalStore(subscribe, snapshot)
export function buyerDestination(value) {
  if (
    typeof value !== 'string' ||
    !/^\/(?:products(?:\/[1-9]\d*)?|buyer\/(?:dashboard|cart|orders(?:\/[1-9]\d*)?|checkout(?:\/confirmation\/[1-9]\d*)?))\/?(?:\?[^#]*)?$/.test(
      value,
    )
  )
    return null
  if (
    value.includes('\\') ||
    Array.from(value).some(
      (char) => char.charCodeAt(0) < 32 || char.charCodeAt(0) === 127,
    )
  )
    return null
  return value
}

export function authHref(path, returnTo) {
  return buyerDestination(returnTo)
    ? path +
        (path.includes('?') ? '&' : '?') +
        new URLSearchParams({ next: returnTo })
    : path
}
export function navigate(url, { replace = false, state = {} } = {}) {
  window.history.replaceState(
    { ...window.history.state, scroll: window.scrollY },
    '',
  )
  window.history[replace ? 'replaceState' : 'pushState'](state, '', url)
  window.dispatchEvent(new Event(event))
  if (!url.includes('#')) window.scrollTo(0, state.scroll || 0)
}
export function catalogueOrigin() {
  if (window.location.pathname === '/products')
    return {
      url: window.location.pathname + window.location.search,
      scroll: window.scrollY,
    }
  return window.history.state?.catalogue || { url: '/products', scroll: 0 }
}
