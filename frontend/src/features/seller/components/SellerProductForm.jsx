import { useEffect, useRef, useState } from 'react'
import { Notice } from '../../../components/marketplace/States'
import { liveCurrency } from '../../catalogue/apiService'

const fields = [
  { key: 'name', label: 'Product name', required: true, max: 255 },
  { key: 'category', label: 'Category', required: true, max: 100 },
  { key: 'pack_size', label: 'Pack size', required: true, max: 100 },
  { key: 'origin', label: 'Origin', required: true, max: 100 },
  { key: 'price', label: 'Price', required: true, inputMode: 'decimal' },
  {
    key: 'stock_quantity',
    label: 'Stock quantity',
    required: true,
    inputMode: 'numeric',
  },
  { key: 'description', label: 'Description', required: true, multiline: true },
  { key: 'image_url', label: 'Image URL', max: 2048, type: 'url' },
  { key: 'ingredients', label: 'Ingredients', multiline: true },
  { key: 'allergens', label: 'Allergens', multiline: true },
  { key: 'packaging', label: 'Packaging', multiline: true },
  { key: 'shelf_life', label: 'Shelf life', max: 100 },
  {
    key: 'storage_instructions',
    label: 'Storage instructions',
    multiline: true,
  },
]

function fieldError({ key, label, required, max }, value) {
  if (!value) return required ? `${label} is required.` : null
  if (max && [...value].length > max) return `Use at most ${max} characters.`
  if (key === 'price') {
    if (!/^(?:\d+(?:\.\d*)?|\.\d+)$/.test(value) || !/[1-9]/.test(value))
      return 'Enter a positive decimal price.'
    const [whole = '', fraction = ''] = value.split('.')
    if (
      whole.replace(/^0+/, '').length > 10 ||
      fraction.replace(/0+$/, '').length > 2
    )
      return 'Use at most 10 whole-number digits and 2 decimal places.'
  }
  if (
    key === 'stock_quantity' &&
    (!/^\d+$/.test(value) || Number(value) > 2147483647)
  )
    return 'Enter a whole number between 0 and 2,147,483,647.'
  if (key === 'image_url') {
    try {
      const url = new URL(value)
      if (
        /^https?:\/\//i.test(value) &&
        url.hostname &&
        url.href.length <= 2048
      )
        return null
    } catch {
      // Use the field error below for invalid URLs.
    }
    return 'Enter a valid HTTP or HTTPS image URL.'
  }
  return null
}

export function SellerProductForm({ product, onSave }) {
  const [draft, setDraft] = useState(() =>
    Object.fromEntries(
      fields.map(({ key }) => [key, String(product?.[key] ?? '')]),
    ),
  )
  const [errors, setErrors] = useState({})
  const [message, setMessage] = useState('')
  const [saving, setSaving] = useState(false)
  const pending = useRef(null)
  useEffect(() => () => pending.current?.abort(), [])

  async function submit(event) {
    event.preventDefault()
    if (pending.current) return
    const payload = {}
    const invalid = {}
    for (const field of fields) {
      const { key, required } = field
      if (product && key === 'stock_quantity') continue
      if (product && draft[key] === String(product[key] ?? '')) continue
      const value = draft[key].trim()
      if (product && (value || null) === product[key]) continue
      const error = fieldError(field, value)
      if (error) invalid[key] = error
      else if (key === 'stock_quantity') payload[key] = Number(value)
      else if (value || required || product) payload[key] = value || null
    }
    setErrors(invalid)
    setMessage('')
    if (Object.keys(invalid).length) {
      setMessage('Please check the highlighted fields.')
      return
    }
    if (!Object.keys(payload).length) {
      setMessage('Change at least one product field before saving.')
      return
    }

    const controller = new AbortController()
    pending.current = controller
    setSaving(true)
    try {
      await onSave(payload, controller.signal)
    } catch (error) {
      if (!controller.signal.aborted) {
        setErrors(error.fields || {})
        setMessage(error.message)
      }
    } finally {
      if (!controller.signal.aborted) {
        pending.current = null
        setSaving(false)
      }
    }
  }

  return (
    <form
      className="market-panel seller-product-form"
      noValidate
      onSubmit={submit}
      aria-busy={saving}
    >
      {message && <Notice error>{message}</Notice>}
      <fieldset disabled={saving} className="seller-product-fields">
        <legend className="sr-only">Product details</legend>
        {fields.map(
          ({ key, label, required, max, multiline, type, inputMode }) => {
            const readOnly = Boolean(product && key === 'stock_quantity')
            const id = `seller-product-${key}`
            const Input = multiline ? 'textarea' : 'input'
            return (
              <div
                className={multiline ? 'seller-product-wide' : undefined}
                key={key}
              >
                <label htmlFor={id}>
                  {label}
                  {!required && ' (optional)'}
                </label>
                <Input
                  id={id}
                  name={key}
                  value={draft[key]}
                  required={required && !readOnly}
                  readOnly={readOnly}
                  type={multiline ? undefined : type || 'text'}
                  rows={multiline ? 3 : undefined}
                  inputMode={inputMode}
                  maxLength={max}
                  aria-invalid={Boolean(errors[key]) || undefined}
                  aria-describedby={
                    errors[key]
                      ? `${id}-error`
                      : ['price', 'stock_quantity'].includes(key)
                        ? `${id}-hint`
                        : undefined
                  }
                  onChange={(event) => {
                    const value = event.target.value
                    setDraft((previous) => ({ ...previous, [key]: value }))
                    setErrors((previous) => ({ ...previous, [key]: '' }))
                  }}
                />
                {key === 'price' && (
                  <small id={`${id}-hint`}>
                    {liveCurrency
                      ? `Enter the price per pack in ${liveCurrency}.`
                      : 'Currency not configured.'}
                  </small>
                )}
                {readOnly && (
                  <small id={`${id}-hint`}>
                    Stock is read-only when editing.
                  </small>
                )}
                {errors[key] && (
                  <p className="seller-field-error" id={`${id}-error`}>
                    {errors[key]}
                  </p>
                )}
              </div>
            )
          },
        )}
      </fieldset>
      <div className="seller-product-actions">
        <button className="market-primary" type="submit" disabled={saving}>
          {saving ? 'Saving…' : product ? 'Save changes' : 'Create product'}
        </button>
        <a className="market-outline" href="/seller/products">
          Cancel
        </a>
      </div>
    </form>
  )
}
