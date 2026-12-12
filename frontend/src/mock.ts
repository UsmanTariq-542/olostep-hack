import eastern from '../../tests/fixtures/eastern-oven.menu.json'
import delish from '../../tests/fixtures/delish-pizza-bar.menu.json'
import caprinos from '../../tests/fixtures/caprinos.menu.json'
import papaJohns from '../../tests/fixtures/papa-johns.menu.json'
import reviewsCapture from '../../tests/fixtures/delish-pizza-bar.reviews.json'
import type { ActionBrief, Business, BusinessIn, Competitor, Credentials, RunOut } from './types'

const token = 'rivalbite-fixture-session'
const menuCaptures = [delish, caprinos, papaJohns]
const competitors: Competitor[] = menuCaptures.map((capture, index) => {
  const menu = JSON.parse(capture.response.result.json_content)
  const url = capture.request.url_to_scrape
  return {
    id: index + 1,
    name: menu.restaurant || 'Papa Johns - Johar Town',
    foodpanda_url: url,
    included: true,
  }
})
const ownMenu = JSON.parse(eastern.response.result.json_content)
const reviews: { text: string }[] = JSON.parse(reviewsCapture.response.result.json_content).reviews

function read<T>(key: string): T | null {
  const value = sessionStorage.getItem('rivalbite.mock.' + key)
  return value ? JSON.parse(value) as T : null
}

function save<T>(key: string, value: T): T {
  sessionStorage.setItem('rivalbite.mock.' + key, JSON.stringify(value))
  return value
}

export function mockFetch(path: string, options: { method: string; headers: Headers; body?: string }): Response {
  if (path === '/auth/login' || path === '/auth/signup') {
    const credentials: Credentials = JSON.parse(options.body ?? '{}')
    if (!credentials.email || !credentials.password || credentials.password.length < 6) {
      return Response.json({ detail: 'Enter an email and a password of at least six characters.' }, { status: 422 })
    }
    return Response.json({ access_token: token, token_type: 'bearer' })
  }
  if (options.headers.get('Authorization') !== `Bearer ${token}`) {
    return Response.json({ detail: 'Session expired.' }, { status: 401 })
  }
  if (path === '/service-areas') {
    return Response.json([{ id: 'johar-town', name: 'Johar Town', neighbours: [] }])
  }
  if (path === '/businesses' && options.method === 'POST') {
    const business: BusinessIn = JSON.parse(options.body ?? '{}')
    return Response.json(save('business', { ...business, id: 1 }))
  }
  const business = read<Business>('business')
  if (business && path === `/businesses/${business.id}/competitors/discover`) {
    return Response.json(competitors)
  }
  if (business && path === `/businesses/${business.id}/runs`) {
    const id = Date.now()
    const run: RunOut = {
      id,
      business_id: business.id,
      status: 'queued',
      started_at: new Date(id).toISOString(),
      progress: competitors.map(({ name }) => ({ name, status: 'pending' })),
    }
    return Response.json(save(`run.${id}`, run), { status: 202 })
  }
  const match = /^\/runs\/(\d+)(\/brief)?$/.exec(path)
  const run = match && read<RunOut>(`run.${match[1]}`)
  if (run && match) {
    const elapsed = Date.now() - run.id
    const complete = elapsed >= 4000
    if (match[2] && complete) {
      const deal = ownMenu.deals.find((entry: string) => entry.startsWith('Deal 3:') || entry.startsWith('Deal 3 ('))
      const quote = reviews.find(({ text }) => text.startsWith('There was no garlic mayo'))
      const brief: ActionBrief = {
        run_id: run.id,
        generated_at: new Date(run.id + 4000).toISOString(),
        change_log: null,
        prose_available: true,
        unavailable: [],
        actions: [
          {
            rank: 1, kind: 'price_gap', title: 'Check the price of your Zinger Burger',
            why: 'Confirm the standalone price shown on the Eastern Oven menu.',
            confidence: 'high', effort: 'low',
            evidence: [{ kind: 'link', url: eastern.request.url_to_scrape }],
          },
          {
            rank: 2, kind: 'rival_deal', title: 'Review your small pizza and drink Deal',
            why: 'Check the captured example before comparing it with your current Deal.',
            confidence: 'medium', effort: 'low',
            evidence: [{ kind: 'link', url: eastern.request.url_to_scrape, text: deal }],
          },
          {
            rank: 3, kind: 'rival_weakness', title: 'Check that sauce goes out with orders',
            why: 'A Delish Pizza Bar review mentioned missing garlic mayo.',
            confidence: 'low', effort: 'low',
            evidence: [{ kind: 'quote', url: reviewsCapture.request.url_to_scrape, text: quote?.text }],
          },
        ],
      }
      return Response.json(brief)
    }
    if (!match[2]) {
      return Response.json({
        ...run,
        status: complete ? 'completed' : 'running',
        finished_at: complete ? new Date(run.id + 4000).toISOString() : null,
        progress: run.progress.map(({ name }) => ({ name, status: complete ? 'done' : 'scraping' })),
      } satisfies RunOut)
    }
  }
  return Response.json({ detail: 'Data unavailable. Start from Business setup.' }, { status: 404 })
}
