import eastern from '../../tests/fixtures/eastern-oven.menu.json'
import delish from '../../tests/fixtures/delish-pizza-bar.menu.json'
import caprinos from '../../tests/fixtures/caprinos.menu.json'
import papaJohns from '../../tests/fixtures/papa-johns.menu.json'
import reviewsCapture from '../../tests/fixtures/delish-pizza-bar.reviews.json'
import type { ActionBrief, BasketItem, BasketPrice, Business, BusinessIn, Competitor, Credentials, RunOut, ServiceArea } from './types'

const demoEmail = 'preview@example.com'
const areas: ServiceArea[] = [
  { id: 'johar-town', name: 'Johar Town', neighbours: ['faisal-town', 'wapda-town'] },
  { id: 'faisal-town', name: 'Faisal Town', neighbours: ['johar-town', 'model-town'] },
  { id: 'wapda-town', name: 'Wapda Town', neighbours: ['johar-town'] },
  { id: 'model-town', name: 'Model Town', neighbours: ['faisal-town', 'gulberg'] },
  { id: 'gulberg', name: 'Gulberg', neighbours: ['model-town', 'cantt'] },
  { id: 'cantt', name: 'Cantt', neighbours: ['gulberg', 'dha'] },
  { id: 'dha', name: 'DHA', neighbours: ['cantt'] },
  { id: 'iqbal-town', name: 'Iqbal Town', neighbours: [] },
]
const basket: BasketItem[] = [
  { id: 'pizza_small', label: 'Small classic pizza' },
  { id: 'pizza_medium', label: 'Medium classic pizza' },
  { id: 'pizza_large', label: 'Large classic pizza' },
  { id: 'pizza_slice', label: 'Classic pizza slice' },
  { id: 'zinger_burger', label: 'Zinger Burger' },
  { id: 'beef_burger', label: 'Single beef burger' },
  { id: 'grilled_chicken_burger', label: 'Grilled chicken burger' },
  { id: 'veggie_burger', label: 'Veggie burger' },
  { id: 'creamy_pasta', label: 'Creamy pasta (single serving)' },
  { id: 'red_sauce_pasta', label: 'Red-sauce pasta (single serving)' },
  { id: 'lasagna', label: 'Lasagna (single serving)' },
  { id: 'chicken_wrap', label: 'Chicken wrap' },
  { id: 'shawarma', label: 'Chicken shawarma' },
  { id: 'paratha_roll', label: 'Chicken paratha roll' },
  { id: 'chicken_sandwich', label: 'Chicken sandwich' },
  { id: 'fried_chicken', label: 'Fried chicken (2 pcs)' },
  { id: 'tenders', label: 'Chicken tenders (3 pcs)' },
  { id: 'nuggets', label: 'Chicken nuggets (6 pcs)' },
  { id: 'fries', label: 'Regular fries' },
  { id: 'loaded_fries', label: 'Loaded fries (regular)' },
  { id: 'wings', label: 'Wings (6 pcs)' },
  { id: 'garlic_bread', label: 'Garlic bread (4 pcs)' },
  { id: 'onion_rings', label: 'Onion rings (6 pcs)' },
  { id: 'soft_drink', label: 'Single-serve soft drink (330–350 ml)' },
  { id: 'drink_1_5l', label: '1.5 L drink' },
  { id: 'water', label: 'Bottled water (500 ml)' },
  { id: 'milkshake', label: 'Regular milkshake' },
  { id: 'brownie', label: 'Chocolate brownie' },
  { id: 'ice_cream', label: 'Vanilla ice cream (1 scoop)' },
  { id: 'burger_deal', label: 'Burger Deal (burger, fries and drink)' },
  { id: 'small_pizza_deal', label: 'Small pizza and drink Deal' },
  { id: 'family_deal', label: 'Family Deal' },
]
const fixtureMatches: Record<string, string> = {
  zinger_burger: 'Zinger Burger', fries: 'French Fries', wings: 'Wings',
  creamy_pasta: 'Creamy Pasta', soft_drink: 'Pepsi - 350 ml', water: 'Aquafina Water - 500 ml',
}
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
  const value = localStorage.getItem('rivalbite.mock.' + key)
  return value ? JSON.parse(value) as T : null
}

function save<T>(key: string, value: T): T {
  localStorage.setItem('rivalbite.mock.' + key, JSON.stringify(value))
  return value
}

async function previewPassword(email: string, password: string) {
  const data = new TextEncoder().encode(JSON.stringify([email, password]))
  const digest = await crypto.subtle.digest('SHA-256', data)
  return Array.from(new Uint8Array(digest)).join(',')
}

export async function mockFetch(path: string, options: { method: string; headers: Headers; body?: string }): Promise<Response> {
  if (path === '/auth/login' || path === '/auth/signup') {
    const credentials: Credentials = JSON.parse(options.body ?? '{}')
    if (!credentials.email || !credentials.password || credentials.password.length < 6) {
      return Response.json({ detail: 'Enter an email and a password of at least six characters.' }, { status: 422 })
    }
    const email = credentials.email.trim().toLowerCase()
    const accountKey = `account.${email}`
    const account = read<string>(accountKey)
    const password = await previewPassword(email, credentials.password)
    if (path === '/auth/signup') {
      if (account || email === demoEmail) return Response.json({ detail: 'Email already exists.' }, { status: 409 })
      save(accountKey, password)
    } else if (email === demoEmail ? credentials.password !== 'preview123' : password !== account) {
      return Response.json({ detail: 'Incorrect credentials.' }, { status: 401 })
    }
    const token = crypto.randomUUID()
    save(`session.${token}`, email)
    return Response.json({ access_token: token, token_type: 'bearer' })
  }
  const token = options.headers.get('Authorization')?.match(/^Bearer (.+)$/)?.[1]
  const owner = token && read<string>(`session.${token}`)
  if (!owner) {
    return Response.json({ detail: 'Session expired.' }, { status: 401 })
  }
  if (path === '/service-areas') {
    return Response.json(areas)
  }
  if (path === '/basket') return Response.json(basket)
  const businessKey = `businesses.${owner}`
  const businesses = read<Business[]>(businessKey) ?? []
  if (path === '/businesses') {
    if (options.method === 'GET') return Response.json(businesses)
    const input: BusinessIn = JSON.parse(options.body ?? '{}')
    const lastId = read<number>('last-business-id') ?? 0
    const business = { ...input, id: save('last-business-id', lastId + 1) }
    save(businessKey, [...businesses, business])
    return Response.json(business, { status: 201 })
  }
  const businessId = Number(/^\/businesses\/(\d+)/.exec(path)?.[1])
  const business = businesses.find(entry => entry.id === businessId)
  const priceKey = `basket-prices.${owner}.${businessId}`
  const confirmed = read<BasketPrice[]>(priceKey) ?? []
  if (business && path === `/businesses/${business.id}`) return Response.json(business)
  if (business && path === `/businesses/${business.id}/own-menu/extract`) {
    const prices: BasketPrice[] = basket.map(({ id }) => {
      const item = business.foodpanda_url === eastern.request.url_to_scrape
        ? ownMenu.menu_items.find((item: { name: string }) => item.name === fixtureMatches[id])
        : undefined
      const rawPrice: string | undefined = item?.price_pkr
      return {
        basket_item_id: id,
        price_pkr: rawPrice ? Number(rawPrice.replace(/[^\d]/g, '')) : null,
        source: business.foodpanda_url ? 'foodpanda' : 'website',
        is_minimum: /^from\b/i.test(rawPrice ?? ''),
      }
    })
    return Response.json(prices)
  }
  if (business && path === `/businesses/${business.id}/basket-prices`) {
    if (options.method === 'GET') return Response.json(confirmed)
    const prices: BasketPrice[] = JSON.parse(options.body ?? '{}').prices
    const valid = Array.isArray(prices) && prices.every(price =>
      basket.some(item => item.id === price.basket_item_id) &&
      Number.isSafeInteger(price.price_pkr) && (price.price_pkr ?? 0) > 0,
    )
    if (!valid) return Response.json({ detail: 'Enter valid whole PKR prices for Basket Items.' }, { status: 422 })
    return Response.json(save(priceKey, prices))
  }
  if (business && path === `/businesses/${business.id}/competitors/discover`) {
    return Response.json(competitors)
  }
  if (business && path === `/businesses/${business.id}/runs`) {
    const runIdsKey = `run-ids.${owner}.${businessId}`
    const runIds = read<number[]>(runIdsKey) ?? []
    if (options.method === 'GET') {
      return Response.json(runIds.map(id => runStatus(read<RunOut>(`run.${owner}.${id}`)!)))
    }
    const id = Math.max(Date.now(), (read<number>('last-run-id') ?? 0) + 1)
    save('last-run-id', id)
    const run: RunOut = {
      id,
      business_id: business.id,
      status: 'queued',
      started_at: new Date(id).toISOString(),
      progress: competitors.map(({ name }) => ({ name, status: 'pending' })),
    }
    save(runIdsKey, [id, ...runIds])
    return Response.json(save(`run.${owner}.${id}`, run), { status: 202 })
  }
  const match = /^\/runs\/(\d+)(\/brief)?$/.exec(path)
  const run = match && read<RunOut>(`run.${owner}.${match[1]}`)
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
      return Response.json(runStatus(run))
    }
  }
  return Response.json({ detail: 'Data unavailable. Start from Business setup.' }, { status: 404 })
}

function runStatus(run: RunOut): RunOut {
  const complete = Date.now() - run.id >= 4000
  return {
    ...run,
    status: complete ? 'completed' : 'running',
    finished_at: complete ? new Date(run.id + 4000).toISOString() : null,
    progress: run.progress.map(({ name }) => ({ name, status: complete ? 'done' : 'scraping' })),
  }
}
