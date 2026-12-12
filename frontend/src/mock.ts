import eastern from '../../tests/fixtures/eastern-oven.menu.json'
import delish from '../../tests/fixtures/delish-pizza-bar.menu.json'
import caprinos from '../../tests/fixtures/caprinos.menu.json'
import papaJohns from '../../tests/fixtures/papa-johns.menu.json'
import reviewsCapture from '../../tests/fixtures/delish-pizza-bar.reviews.json'
import searchCapture from '../../tests/fixtures/search.johar-town-pizza.json'
import { restaurantLabel, restaurantUrl } from './foodpanda'
import type { ActionBrief, BasketItem, BasketPrice, Business, BusinessIn, Competitor, Credentials, RunOut, ServiceArea } from './types'

const demoEmail = 'preview@example.com'
const queueTime = 500
const collectionTime = 2000
const concurrentCollections = 3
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
type CapturedMenu = {
  restaurant: string
  rating: string | null
  review_count: string | null
  menu_items: { name: string; size: string | null; price_pkr: string | null }[]
  deals: string[]
}
const capturedMenus = new Map(menuCaptures.map(capture => [
  capture.request.url_to_scrape, JSON.parse(capture.response.result.json_content) as CapturedMenu,
] as const)) as Map<string, CapturedMenu>
const searchURLs = [...new Set(searchCapture.response.result.links
  .map(link => restaurantUrl(link.url.replace(/\/reviews(?:\?.*)?$/, '')))
  .filter((url): url is string => url !== null))]

function toCompetitor(url: string, suggested = false): Competitor {
  const menu = capturedMenus.get(url)
  const rating = Number.parseFloat(menu?.rating ?? '')
  return {
    name: menu?.restaurant || restaurantLabel(url),
    foodpanda_url: url,
    included: true,
    rating: Number.isFinite(rating) ? rating : null,
    review_count: menu?.review_count ?? null,
    similarity_reason: suggested ? 'Pizza restaurant found in the Johar Town search.' : null,
  }
}

function capturedPrice(raw: string | null | undefined) {
  const amount = raw?.match(/^(?:from\s+)?(?:rs\.?\s*)?([\d,]+(?:\.\d{1,2})?)$/i)?.[1]
  return amount === undefined ? null : Math.round(Number(amount.replaceAll(',', '')))
}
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
  if (path === '/health') return Response.json({ status: 'ok', fixtures_mode: true })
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
        price_pkr: capturedPrice(rawPrice),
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
  const competitorKey = `competitors.${owner}.${businessId}`
  const ownURL = restaurantUrl(business?.foodpanda_url ?? '')
  if (business && path === `/businesses/${business.id}/competitors/discover`) {
    const candidates = searchURLs
      .filter(url => url !== ownURL && (!/eastern oven/i.test(business.name) || url !== eastern.request.url_to_scrape))
      .sort((left, right) => Number(capturedMenus.has(right)) - Number(capturedMenus.has(left)))
      .slice(0, 4)
    const proposals = business.service_area_id === 'johar-town' ? candidates.map(url => toCompetitor(url, true)) : []
    return Response.json(proposals)
  }
  if (business && path === `/businesses/${business.id}/competitors`) {
    if (options.method === 'GET') return Response.json(read<Competitor[]>(competitorKey) ?? [])
    const input: Competitor[] = JSON.parse(options.body ?? '{}').competitors
    if (!Array.isArray(input) || input.length > 5) return Response.json({ detail: 'Include up to five Competitors.' }, { status: 422 })
    const urls = input.map(item => restaurantUrl(item.foodpanda_url))
    const invalid = urls.some(url => !url || url === ownURL) || new Set(urls).size !== urls.length
    if (invalid) return Response.json({ detail: 'Enter unique Foodpanda restaurant URLs other than your own.' }, { status: 422 })
    return Response.json(save(competitorKey, input.map((item, index) => ({
      ...toCompetitor(urls[index]!), similarity_reason: item.similarity_reason, included: item.included,
    }))))
  }
  if (business && path === `/businesses/${business.id}/runs`) {
    const runIdsKey = `run-ids.${owner}.${businessId}`
    const runIds = read<number[]>(runIdsKey) ?? []
    if (options.method === 'GET') {
      return Response.json(runIds.map(id => runStatus(read<RunOut>(`run.${owner}.${id}`)!)))
    }
    const competitors = (read<Competitor[]>(competitorKey) ?? []).filter(item => item.included)
    if (competitors.length < 2) return Response.json({ detail: 'Include at least two Competitors.' }, { status: 409 })
    const id = Math.max(Date.now(), (read<number>('last-run-id') ?? 0) + 1)
    save('last-run-id', id)
    const run: RunOut = {
      id,
      business_id: business.id,
      status: 'queued',
      started_at: new Date(id).toISOString(),
      progress: competitors.map(({ name, foodpanda_url }) => capturedMenus.has(foodpanda_url)
        ? { name, status: 'pending' }
        : { name, status: 'pending', error: 'No menu capture is available in fixture mode.' }),
    }
    save(runIdsKey, [id, ...runIds])
    save(`run-input.${owner}.${id}`, { competitors, prices: confirmed })
    return Response.json(save(`run.${owner}.${id}`, run), { status: 202 })
  }
  const match = /^\/runs\/(\d+)(\/brief)?$/.exec(path)
  const run = match && read<RunOut>(`run.${owner}.${match[1]}`)
  if (run && match) {
    const current = runStatus(run)
    if (match[2] && current.status === 'completed') {
      const input = read<{ competitors: Competitor[]; prices: BasketPrice[] }>(`run-input.${owner}.${run.id}`)
      const ownFries = input?.prices.find(price => price.basket_item_id === 'fries' && !price.is_minimum)?.price_pkr
      const matchedFries = input?.competitors.flatMap(competitor => {
        const item = capturedMenus.get(competitor.foodpanda_url)?.menu_items.find(item => item.name === 'Plain Fries')
        const price = capturedPrice(item?.price_pkr)
        return item && price !== null ? [{ price, kind: 'link', url: competitor.foodpanda_url,
          text: `${competitor.name}: ${item.name}, PKR ${price.toLocaleString('en-PK')}` }] : []
      }) ?? []
      const sortedPrices = matchedFries.map(item => item.price).sort((a, b) => a - b)
      const middle = Math.floor(sortedPrices.length / 2)
      const median = sortedPrices.length
        ? (sortedPrices[middle] + sortedPrices[Math.floor((sortedPrices.length - 1) / 2)]) / 2 : null
      const hasComparison = ownFries != null && median !== null
      const deal = ownMenu.deals.find((entry: string) => entry.startsWith('Deal 3:') || entry.startsWith('Deal 3 ('))
      const sauceReviews = reviews.filter(({ text }) => /garlic mayo sauce|jo sath sauce/i.test(text))
      const hasSauceTheme = sauceReviews.length >= 2 && input?.competitors.some(competitor =>
        competitor.foodpanda_url === delish.request.url_to_scrape,
      )
      const selectedWithCapture = input?.competitors.find(competitor => capturedMenus.has(competitor.foodpanda_url))
      const previousRunId = (read<number[]>(`run-ids.${owner}.${run.business_id}`) ?? []).find(previousId => {
        const previous = read<RunOut>(`run.${owner}.${previousId}`)
        return previousId < run.id && previous && runStatus(previous, run.id).status === 'completed'
      })
      const brief: ActionBrief = {
        run_id: run.id,
        generated_at: current.finished_at ?? current.started_at,
        // Fixture Runs reuse the same captures. There are no before/after changes to report.
        change_log: previousRunId ? { previous_run_id: previousRunId, changes: [] } : null,
        prose_available: true,
        unavailable: run.progress.flatMap(item => item.error ? [{ name: item.name, reason: item.error }] : []),
        actions: [
          {
            rank: 1, kind: hasComparison ? 'price_gap' : 'rival_deal',
            title: hasComparison ? 'Compare your regular fries price' : 'Review the Zinger Combo format',
            why: hasComparison
              ? `Your confirmed price is PKR ${ownFries.toLocaleString('en-PK')}. The median of ${matchedFries.length} captured Competitor prices is PKR ${median.toLocaleString('en-PK')}.`
              : 'The Eastern Oven capture shows a Zinger Combo that includes fries and a drink.',
            confidence: 'medium', effort: 'low',
            evidence: hasComparison ? matchedFries.map(({ kind, url, text }) => ({ kind, url, text }))
              : [{ kind: 'link', url: eastern.request.url_to_scrape, text: 'Zinger Combo: 1 zinger burger, 1 fries, 1 drink' }],
          },
          {
            rank: 2, kind: 'rival_deal', title: 'Review your small pizza and drink Deal',
            why: 'Check the captured example before comparing it with your current Deal.',
            confidence: 'medium', effort: 'low',
            evidence: [{ kind: 'link', url: eastern.request.url_to_scrape, text: deal }],
          },
          {
            rank: 3, kind: hasSauceTheme ? 'rival_weakness' : 'rival_deal',
            title: hasSauceTheme ? 'Check that sauce goes out with orders' : 'Review a selected Competitor’s menu',
            why: hasSauceTheme ? `${sauceReviews.length} captured Delish Pizza Bar reviews mention missing sauce or dissatisfaction with the sauce.`
              : `Use the ${selectedWithCapture?.name ?? 'captured'} menu to compare how items and Deals are presented.`,
            confidence: 'low', effort: 'low',
            evidence: hasSauceTheme ? sauceReviews.slice(0, 2).map(({ text }) => ({ kind: 'quote', url: reviewsCapture.request.url_to_scrape, text }))
              : [{ kind: 'link', url: selectedWithCapture?.foodpanda_url ?? eastern.request.url_to_scrape }],
          },
        ],
      }
      return Response.json(brief)
    }
    if (!match[2]) {
      return Response.json(current)
    }
    if (current.status === 'insufficient_data') return Response.json({ detail: current.message }, { status: 409 })
  }
  return Response.json({ detail: 'Data unavailable. Start from Business setup.' }, { status: 404 })
}

function runStatus(run: RunOut, now = Date.now()): RunOut {
  const elapsed = now - run.id - queueTime
  const duration = Math.ceil(run.progress.length / concurrentCollections) * collectionTime
  const complete = elapsed >= duration
  const insufficient = run.progress.filter(item => !item.error).length < 2
  return {
    ...run,
    status: complete ? insufficient ? 'insufficient_data' : 'completed' : elapsed < 0 ? 'queued' : 'running',
    message: complete && insufficient ? 'At least two Competitors need captured menus to produce an Action Brief.' : null,
    finished_at: complete ? new Date(run.id + queueTime + duration).toISOString() : null,
    credits_used: complete ? 0 : null,
    progress: run.progress.map(({ name, error }, index) => {
      const timeInBatch = elapsed - Math.floor(index / concurrentCollections) * collectionTime
      if (timeInBatch < 0) return { name, status: 'pending' }
      if (timeInBatch < collectionTime) return { name, status: 'scraping' }
      return { name, status: error ? 'failed' : 'done', error }
    }),
  }
}
