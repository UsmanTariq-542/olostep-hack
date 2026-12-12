import type { ActionBrief, Business, BusinessIn, Competitor, Credentials, RunOut, ServiceArea, TokenResponse } from './types'

export const mockMode = import.meta.env.VITE_MOCK === '1'
const baseURL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
const tokenKey = mockMode ? 'rivalbite.mock-token' : 'rivalbite.token'
const sessionEvent = 'rivalbite-session'

export const session = {
  get: () => sessionStorage.getItem(tokenKey),
  set(token: string | null) {
    if (token) sessionStorage.setItem(tokenKey, token)
    else sessionStorage.removeItem(tokenKey)
    window.dispatchEvent(new Event(sessionEvent))
  },
  subscribe(listener: () => void) {
    window.addEventListener(sessionEvent, listener)
    return () => window.removeEventListener(sessionEvent, listener)
  },
}

async function request<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  const token = session.get()
  const isProtected = !path.startsWith('/auth/') && path !== '/health'
  const headers = new Headers()
  if (isProtected && token) headers.set('Authorization', `Bearer ${token}`)
  if (data !== undefined) headers.set('Content-Type', 'application/json')
  const options = { method, headers, body: data === undefined ? undefined : JSON.stringify(data) }
  const response = mockMode
    ? await (await import('./mock')).mockFetch(path, options)
    : await fetch(baseURL + path, options)
  if (response.status === 401 && isProtected && session.get() === token) session.set(null)
  const body = await response.json().catch(() => null)
  if (!response.ok) {
    throw new Error(typeof body?.detail === 'string' ? body.detail : `Request failed (${response.status}).`)
  }
  return body as T
}

export const api = {
  authenticate: (mode: 'login' | 'signup', data: Credentials) =>
    request<TokenResponse>(`/auth/${mode}`, 'POST', data),
  areas: () => request<ServiceArea[]>('/service-areas'),
  createBusiness: (data: BusinessIn) => request<Business>('/businesses', 'POST', data),
  discover: (id: number) => request<Competitor[]>(`/businesses/${id}/competitors/discover`, 'POST'),
  startRun: (id: number) => request<RunOut>(`/businesses/${id}/runs`, 'POST'),
  run: (id: number) => request<RunOut>(`/runs/${id}`),
  brief: (id: number) => request<ActionBrief>(`/runs/${id}/brief`),
}
