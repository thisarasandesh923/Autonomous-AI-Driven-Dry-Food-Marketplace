import { useCallback } from 'react'
import { useResource } from '../../api/useResource'
import { sellerApi } from './api'

export function useSellerProducts(userId, request) {
  const load = useCallback(
    (signal) => sellerApi.products(request, signal),
    [request],
  )
  return useResource(`seller-products:${userId}`, load)
}
