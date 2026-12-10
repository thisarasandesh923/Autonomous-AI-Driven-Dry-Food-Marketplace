import { useCallback, useRef, useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import { useResource } from '../../api/useResource'
import { CartContext } from './CartContext'
import { cartApi } from './api'

export function CartProvider({ children }) {
  const { user, token, request } = useAuth()
  return (
    <BuyerCart
      key={token}
      enabled={user?.role === 'buyer' && Boolean(token)}
      request={request}
    >
      {children}
    </BuyerCart>
  )
}

function BuyerCart({ enabled, request, children }) {
  const [revision, setRevision] = useState(0)
  const [confirmedOrder, setConfirmedOrder] = useState(null)
  const [pending, setPending] = useState(false)
  const inFlight = useRef(false)
  const checkoutAttempt = useRef(null)
  const refresh = useCallback(() => setRevision((value) => value + 1), [])
  const fetchCart = useCallback(
    (signal) =>
      enabled ? cartApi.read(request, signal) : Promise.resolve(null),
    [enabled, request],
  )
  const resource = useResource(`${enabled}:${revision}`, fetchCart)

  async function mutate(action) {
    if (inFlight.current)
      throw new Error('A cart request is already in progress.')
    inFlight.current = true
    setPending(true)
    try {
      const result = await action()
      refresh()
      return result
    } finally {
      inFlight.current = false
      setPending(false)
    }
  }

  async function checkout(delivery, cartSignature) {
    return mutate(async () => {
      const signature = JSON.stringify([delivery, cartSignature])
      if (checkoutAttempt.current?.signature !== signature) {
        checkoutAttempt.current = { signature, key: crypto.randomUUID() }
      }
      const order = await cartApi.checkout(
        request,
        delivery,
        checkoutAttempt.current.key,
      )
      if (!Number.isSafeInteger(order?.id) || order.id < 1)
        throw new Error(
          'The order response could not be verified. Try again with the same delivery information.',
        )
      checkoutAttempt.current = null
      setConfirmedOrder(order)
      return order
    })
  }

  return (
    <CartContext.Provider
      value={{
        enabled,
        pending,
        confirmedOrder,
        loading: resource.loading,
        error: resource.error,
        data: enabled && !resource.loading ? resource.data : null,
        refresh,
        add: (id, quantity) => mutate(() => cartApi.add(request, id, quantity)),
        update: (id, quantity) =>
          mutate(() => cartApi.update(request, id, quantity)),
        remove: (id) => mutate(() => cartApi.remove(request, id)),
        checkout,
      }}
    >
      {children}
    </CartContext.Provider>
  )
}
