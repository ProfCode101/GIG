import { getAccessToken } from './authToken'

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') ?? '/api'

type ErrorBody = {
  detail?: unknown
}

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function messageFromBody(body: unknown, status: number): string {
  if (status === 401) return 'Please sign in first.'
  if (status === 403) return 'A verified Worker account is required for this request.'

  if (typeof body === 'object' && body !== null && 'detail' in body) {
    const detail = (body as ErrorBody).detail
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) =>
          typeof item === 'object' && item !== null && 'msg' in item && typeof item.msg === 'string'
            ? item.msg
            : null,
        )
        .filter((message): message is string => message !== null)
      if (messages.length) return messages.join(' ')
    }
  }
  return `Request failed (${status}). Please try again.`
}

async function request<T>(path: string, method: 'GET' | 'POST', payload?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = getAccessToken()
  if (token) headers.Authorization = `Bearer ${token}`
  if (payload !== undefined) headers['Content-Type'] = 'application/json'

  let response: Response
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      method,
      headers,
      body: payload === undefined ? undefined : JSON.stringify(payload),
    })
  } catch {
    throw new ApiError(0, 'Unable to reach the server. Check your connection and try again.')
  }

  if (response.status === 204) return undefined as T
  let body: unknown
  try {
    body = await response.json()
  } catch {
    body = null
  }
  if (!response.ok) throw new ApiError(response.status, messageFromBody(body, response.status))
  return body as T
}

export function apiGet<T>(path: string): Promise<T> {
  return request(path, 'GET')
}

export function apiPost<T>(path: string, payload?: unknown): Promise<T> {
  return request(path, 'POST', payload)
}