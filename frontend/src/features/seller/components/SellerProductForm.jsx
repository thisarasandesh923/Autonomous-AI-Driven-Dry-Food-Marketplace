import { useEffect, useRef, useState } from 'react'
import { ProductImage } from '../../catalogue/components/ProductCard'
import { Notice } from '../../../components/marketplace/States'
import { liveCurrency } from '../../catalogue/apiService'

const sections = [
  [
    'Basic product information',
    [
      { key: 'name', label: 'Product name', required: true, max: 255 },
      {
        key: 'description',
        label: 'Description',
        required: true,
        multiline: true,
      },
      { key: 'category', label: 'Category', required: true, max: 100 },
    ],
  ],
  [
    'Pricing and inventory',
    [
      { key: 'price', label: 'Price', required: true, inputMode: 'decimal' },
      {
        key: 'stock_quantity',
        label: 'Stock quantity',
        required: true,
        inputMode: 'numeric',
      },
    ],
  ],
  [
    'Packaging and origin',
    [
      {
        key: 'pack_size',
        label: 'Pack size',
        required: true,
        max: 100,
        example: 'e.g. 150 g',
      },
      {
        key: 'origin',
        label: 'Origin',
        required: true,
        max: 100,
        example: 'e.g. Matale, Sri Lanka',
      },
      { key: 'packaging', label: 'Packaging', multiline: true },
    ],
  ],
  [
    'Food product information',
    [
      { key: 'ingredients', label: 'Ingredients', multiline: true },
      { key: 'allergens', label: 'Allergens', multiline: true },
      { key: 'shelf_life', label: 'Shelf life', max: 100 },
      {
        key: 'storage_instructions',
        label: 'Storage instructions',
        multiline: true,
      },
    ],
  ],
  [
    'Product image',
    [{ key: 'image_url', label: 'Image URL', max: 2048, type: 'url' }],
  ],
]
const fields = sections.flatMap(([, group]) => group)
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
  const formRef = useRef(null)
  const focusInvalid = useRef(false)
  useEffect(() => {
    if (!focusInvalid.current || saving) return
    focusInvalid.current = false
    formRef.current?.querySelector('[aria-invalid="true"]')?.focus()
  }, [errors, saving])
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
      focusInvalid.current = true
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
        focusInvalid.current = true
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
      ref={formRef}
      className="seller-product-form"
      noValidate
      onSubmit={submit}
      aria-busy={saving}
    >
      {message && <Notice error>{message}</Notice>}
      <p>Fields are required unless marked optional.</p>
      {sections.map(([heading, group]) => (
        <fieldset
          key={heading}
          disabled={saving}
          className="seller-product-fields"
        >
          <legend>{heading}</legend>
          {group.map(
            ({
              key,
              label,
              required,
              max,
              multiline,
              type,
              inputMode,
              example,
            }) => {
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
                    placeholder={example}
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
                  {key === 'stock_quantity' && !readOnly && (
                    <small id={`${id}-hint`}>
                      Number of packs ready to sell. Zero-stock listings cannot
                      be purchased.
                    </small>
                  )}
                  {readOnly && (
                    <small id={`${id}-hint`}>
                      Stock is read-only when editing. Checkout and fulfillment
                      cancellation update inventory.
                    </small>
                  )}
                  {key === 'allergens' && (
                    <small>
                      Leave blank if unknown. Only declare allergens you can
                      confirm.
                    </small>
                  )}
                  {key === 'image_url' && (
                    <ProductImage
                      className="sc-preview"
                      image={{
                        url:
                          /^https?:\/\//i.test(draft.image_url) &&
                          draft.image_url,
                      }}
                      name={draft.name || 'Product'}
                    />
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
      ))}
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
