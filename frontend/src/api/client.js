const baseUrl = (
  import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '')
export class ApiError extends Error {
  constructor(status, message, fields = {}, retryAfter = 0) {
    super(message)
    this.status = status
    this.fields = fields
    this.retryAfter = retryAfter
  }
}
async function request(
  method,
  path,
  {
    body,
    token,
    signal,
    headers,
    idempotencyKey,
    fieldAliases = { name: 'fullName' },
  } = {},
) {
  let response
  try {
    response = await fetch(`${baseUrl}${path}`, {
      method,
      signal,
      headers: {
        ...headers,
        Accept: 'application/json',
        ...(body ? { 'Content-Type': 'application/json' } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(idempotencyKey ? { 'Idempotency-Key': idempotencyKey } : {}),
      },
      ...(body ? { body: JSON.stringify(body) } : {}),
    })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new ApiError(
      0,
      'Unable to reach DryLeaf. Check your connection and try again.',
    )
  }
  if (response.status === 204) return null
  const data = await response.json().catch((error) => {
    if (error.name === 'AbortError') throw error
    return null
  })
  if (!response.ok) {
    const fields = {}
    let bodyError
    if (Array.isArray(data?.detail))
      for (const item of data.detail) {
        const [, root, nested] = item.loc || []
        const field =
          root === 'delivery' && typeof nested === 'string' ? nested : root
        if (item.loc?.[0] !== 'body' || !field) {
          bodyError ??= item.msg
          continue
        }
        fields[
          Object.hasOwn(fieldAliases, field) ? fieldAliases[field] : field
        ] = item.msg
      }
    throw new ApiError(
      response.status,
      typeof data?.detail === 'string'
        ? data.detail
        : bodyError ||
            (response.status === 422
              ? 'Please check the highlighted fields.'
              : response.status === 403
                ? 'Access denied.'
                : 'The request could not be completed. Please try again.'),
      fields,
      Number(response.headers?.get?.('Retry-After')) || 0,
    )
  }
  return data
}
export const api = {
  get: (path, options) => request('GET', path, options),
  post: (path, body, options) => request('POST', path, { ...options, body }),
  patch: (path, body, options) => request('PATCH', path, { ...options, body }),
  delete: (path, _body, options) => request('DELETE', path, options),
}
