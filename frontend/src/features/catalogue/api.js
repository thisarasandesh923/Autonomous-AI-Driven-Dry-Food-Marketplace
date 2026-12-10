import { demoEnabled } from '../../config/dataMode'
import { httpCatalogue } from './apiService'
export const catalogueApi = {
  list: async (query, signal, get) =>
    demoEnabled
      ? (await import('../../mocks/catalogueService')).demoCatalogue.list(
          query,
          signal,
        )
      : httpCatalogue.list(query, signal, get),
  detail: async (id, signal, get) =>
    demoEnabled
      ? (await import('../../mocks/catalogueService')).demoCatalogue.detail(
          id,
          'GB',
          signal,
        )
      : httpCatalogue.detail(id, signal, get),
}
export const money = (minor, currency = 'USD') =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency }).format(
    minor / 100,
  )
