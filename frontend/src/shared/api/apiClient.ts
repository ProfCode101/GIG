import { getAccessToken } from './authToken'

/** Base URL of the backend. Defaults to the Vite dev proxy (see vite.config.ts). */
const apiBaseUrl: string = import.meta.env.VITE_API_URL ?? '/api'

const genericMessage = 'Something went wrong. Please try again in a moment.'

/** A failed backend request. `code` and `attemptsLeft` come from the backend's JSON error body. */
export class ApiError extends Error {
  readonly status: number
  readonly code?: string
  readonly attemptsLeft?: number
  readonly retryAfterSeconds?: number

  constructor(
    status: number,
    message: string,
    extra: { code?: string; attemptsLeft?: number; retryAfterSeconds?: number } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = extra.code
    this.attemptsLeft = extra.attemptsLeft
    this.retryAfterSeconds = extra.retryAfterSeconds
  }
}

type ErrorBody = {
  detail?: unknown
  code?: string
  attempts_left?: number
  retry_after?: number
}

async function readError(response: Response): Promise<ApiError> {
  let body: ErrorBody = {}
  try {
    body = (await response.json()) as ErrorBody
  } catch {
    // not JSON (e.g. a proxy error page)
  }

  let message = genericMessage
  if (response.status === 401) {
    message = 'Please sign in to continue.'
  } else if (typeof body.detail === 'string' && response.status < 500) {
    message = body.detail
  } else if (response.status === 422) {
    message = 'Please check what you entered and try again.'
  } else if (response.status === 503 && typeof body.detail === 'string') {
    message = body.detail
  }

  return new ApiError(response.status, message, {
    code: body.code,
    attemptsLeft: body.attempts_left,
    retryAfterSeconds: body.retry_after,
  })
}

type Method = 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'

/** Call the backend with JSON and return the parsed JSON reply. Throws ApiError on failure. */
async function apiRequest<T>(
  method: Method,
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData
  if (body !== undefined && !isFormData) headers['Content-Type'] = 'application/json'
  const token = getAccessToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let response: Response
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
      signal,
    })
  } catch {
    if (signal?.aborted) throw new DOMException('The request was aborted.', 'AbortError')
    throw new ApiError(0, 'We couldn’t reach the server. Check your connection and try again.', { code: 'network' })
  }

  if (!response.ok) throw await readError(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const apiGet = <T>(path: string, signal?: AbortSignal) =>
  apiRequest<T>('GET', path, undefined, signal)
export const apiPost = <T>(path: string, body?: unknown, signal?: AbortSignal) =>
  apiRequest<T>('POST', path, body, signal)
export const apiPostForm = <T>(path: string, body: FormData, signal?: AbortSignal) =>
  apiRequest<T>('POST', path, body, signal)
export const apiPatch = <T>(path: string, body: unknown) => apiRequest<T>('PATCH', path, body)
export const apiPut = <T>(path: string, body: unknown) => apiRequest<T>('PUT', path, body)

/** A message that is safe to show for any thrown value. */
export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : genericMessage
}
