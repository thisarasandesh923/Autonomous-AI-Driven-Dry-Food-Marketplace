import { useCallback, useLayoutEffect, useRef, useState } from 'react'
import { useAuth } from '../auth/AuthContext'
import { useResource } from '../../api/useResource'
import { CartContext } from './CartContext'
import { cartApi } from './api'

function readAttempt(storageKey) {
  if (!storageKey) return null
  try {
    const saved = JSON.parse(sessionStorage.getItem(storageKey))
    return typeof saved?.key === 'string' &&
      typeof saved.deliveryHash === 'string'
      ? { key: saved.key, deliveryHash: saved.deliveryHash }
      : null
  } catch {
    return null
  }
}

function saveAttempt(storageKey, attempt) {
  if (!storageKey) return
  try {
    if (attempt) sessionStorage.setItem(storageKey, JSON.stringify(attempt))
    else sessionStorage.removeItem(storageKey)
  } catch {
    // Checkout can still retry in memory if browser storage is unavailable.
  }
}

async function hashDelivery(delivery) {
  const digest = await crypto.subtle.digest(
    'SHA-256',
    new TextEncoder().encode(delivery),
  )
  return Array.from(new Uint8Array(digest), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('')
}

export function CartProvider({ children }) {
  const { user, token, request } = useAuth()
  return (
    <BuyerCart
      key={`${token ?? ''}:${user?.id ?? ''}`}
      buyerId={user?.role === 'buyer' ? user.id : null}
      enabled={user?.role === 'buyer' && Boolean(token)}
      request={request}
    >
      {children}
    </BuyerCart>
  )
}

function BuyerCart({ enabled, buyerId, request, children }) {
  const storageKey = buyerId ? `dryleaf.checkout-attempt.${buyerId}` : null
  const [savedAttempt, setSavedAttempt] = useState(() =>
    readAttempt(storageKey),
  )
  const [revision, setRevision] = useState(0)
  const [confirmedOrder, setConfirmedOrder] = useState(null)
  const [pending, setPending] = useState(false)
  const inFlight = useRef(false)
  const checkoutAttempt = useRef(null)
  const active = useRef(false)
  useLayoutEffect(() => {
    active.current = true
    return () => {
      active.current = false
    }
  }, [])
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

  async function checkout(delivery, { cartSignature, replayOnly = false }) {
    return mutate(async () => {
      const deliveryHash = await hashDelivery(JSON.stringify(delivery))
      if (!active.current) throw new Error('Your checkout session has ended.')
      if (replayOnly && savedAttempt?.deliveryHash !== deliveryHash)
        throw new Error(
          'Enter the same delivery information to recover your checkout.',
        )
      if (!replayOnly && savedAttempt)
        throw new Error(
          'Recover your previous checkout before placing a new order.',
        )

      let attempt = savedAttempt
      if (!replayOnly) {
        const signature = JSON.stringify([deliveryHash, cartSignature])
        if (checkoutAttempt.current?.signature !== signature)
          checkoutAttempt.current = { signature, key: crypto.randomUUID() }
        attempt = { key: checkoutAttempt.current.key, deliveryHash }
      }

      function remember(value) {
        saveAttempt(storageKey, value)
        setSavedAttempt(value)
      }
      remember(attempt)
      let order
      try {
        order = await cartApi.checkout(
          request,
          delivery,
          attempt.key,
          replayOnly,
        )
      } catch (error) {
        if (!active.current) throw error
        if (replayOnly && error.status === 404) {
          checkoutAttempt.current = null
          remember(null)
          refresh()
        } else if (!replayOnly && [409, 422].includes(error.status)) {
          // These checkout responses reject creation before the order is committed.
          remember(null)
        }
        throw error
      }
      if (!Number.isSafeInteger(order?.id) || order.id < 1)
        throw new Error(
          'The order response could not be verified. Try again with the same delivery information.',
        )
      if (active.current) {
        checkoutAttempt.current = null
        remember(null)
        setConfirmedOrder(order)
      }
      return order
    })
  }

  return (
    <CartContext.Provider
      value={{
        enabled,
        pending,
        confirmedOrder,
        canRecoverCheckout: Boolean(savedAttempt),
        loading: resource.loading,
        error: resource.error,
        // The editor keeps its rows mounted during a refresh. Checkout consumes current data.
        lastConfirmedCart: enabled ? resource.data : null,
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
