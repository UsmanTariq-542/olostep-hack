import type { ActionBrief, BasketItem, BasketPrice, BasketPricesIn, Business, BusinessIn, Competitor, CompetitorEntry, Credentials, RunOut, ServiceArea, TokenResponse } from './types'

export const mockMode = import.meta.env.VITE_MOCK === '1'
const baseURL = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '')
const tokenKey = mockMode ? 'rivalbite.mock-token' : 'rivalbite.token'
const sessionEvent = 'rivalbite-session'

export const session = {
  get: () => localStorage.getItem(tokenKey),
  set(token: string | null) {
    if (token) localStorage.setItem(tokenKey, token)
    else localStorage.removeItem(tokenKey)
    window.dispatchEvent(new Event(sessionEvent))
  },
  subscribe(listener: () => void) {
    window.addEventListener(sessionEvent, listener)
    const storageChanged = (event: StorageEvent) => {
      if (event.key === tokenKey || event.key === null) listener()
    }
    window.addEventListener('storage', storageChanged)
    return () => {
      window.removeEventListener(sessionEvent, listener)
      window.removeEventListener('storage', storageChanged)
    }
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
    const detail = typeof body?.detail === 'string' ? body.detail : undefined
    if (path === '/auth/login' && response.status === 401) throw new Error('Email or password is incorrect.')
    if (path === '/auth/signup' && response.status === 409) throw new Error('That email is already registered. Log in to continue.')
    throw new Error(detail || `Request failed (${response.status}).`)
  }
  return body as T
}

export const api = {
  health: () => request<{ status: string; fixtures_mode: boolean }>('/health'),
  authenticate: (mode: 'login' | 'signup', data: Credentials) =>
    request<TokenResponse>(`/auth/${mode}`, 'POST', data),
  areas: () => request<ServiceArea[]>('/service-areas'),
  basket: () => request<BasketItem[]>('/basket'),
  businesses: () => request<Business[]>('/businesses'),
  createBusiness: (data: BusinessIn) => request<Business>('/businesses', 'POST', data),
  updateBusiness: (id: number, data: BusinessIn) => request<Business>(`/businesses/${id}`, 'PUT', data),
  basketPrices: (id: number) => request<BasketPrice[]>(`/businesses/${id}/basket-prices`),
  extractBasket: (id: number) => request<BasketPrice[]>(`/businesses/${id}/own-menu/extract`, 'POST'),
  saveBasket: (id: number, data: BasketPricesIn) => request<BasketPrice[]>(`/businesses/${id}/basket-prices`, 'PUT', data),
  discover: (id: number) => request<Competitor[]>(`/businesses/${id}/competitors/discover`, 'POST'),
  competitors: (id: number) => request<CompetitorEntry[]>(`/businesses/${id}/competitors`),
  saveCompetitors: (id: number, competitors: CompetitorEntry[]) => {
    if (!mockMode && competitors.some(item => 'manual_id' in item)) {
      return Promise.reject(new Error('The live API does not support manual Competitors yet.'))
    }
    return request<CompetitorEntry[]>(`/businesses/${id}/competitors`, 'PUT', { competitors })
  },
  runs: (id: number) => request<RunOut[]>(`/businesses/${id}/runs`),
  startRun: (id: number) => request<RunOut>(`/businesses/${id}/runs`, 'POST'),
  run: (id: number) => request<RunOut>(`/runs/${id}`),
  brief: (id: number) => request<ActionBrief>(`/runs/${id}/brief`),
}
