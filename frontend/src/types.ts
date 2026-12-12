export type RunStatus = 'queued' | 'running' | 'completed' | 'failed' | 'insufficient_data'
export type CompetitorStatus = 'pending' | 'scraping' | 'done' | 'failed'
export type Level = 'low' | 'medium' | 'high'
export type ActionKind = 'price_gap' | 'rival_deal' | 'rival_weakness' | 'own_complaint'
export type PriceSource = 'foodpanda' | 'website' | 'manual'

export interface Credentials { email: string; password: string }
export interface TokenResponse { access_token: string; token_type: string }
export interface ServiceArea { id: string; name: string; neighbours: string[] }
export interface BasketItem { id: string; label: string }
export interface BusinessIn {
  name: string
  website?: string | null
  foodpanda_url?: string | null
  service_area_id: string
}
export interface Business extends BusinessIn { id: number }
export interface BasketPrice {
  basket_item_id: string
  price_pkr: number | null
  source: PriceSource
  is_minimum: boolean
}
export interface BasketPricesIn { prices: BasketPrice[] }
export interface Competitor {
  id?: number | null
  name: string
  foodpanda_url: string
  included: boolean
  rating?: number | null
  review_count?: string | null
  similarity_reason?: string | null
}
export interface CompetitorSetIn { competitors: Competitor[] }
export interface ManualCompetitor {
  manual_id: string
  name: string
  included: boolean
  prices: BasketPrice[]
}
export type CompetitorEntry = Competitor | ManualCompetitor
export interface MenuItem {
  name: string
  size?: string | null
  price_pkr?: number | null
  is_minimum: boolean
  category?: string | null
  basket_item_id?: string | null
}
export interface Deal { text: string; price_pkr?: number | null; was_price_pkr?: number | null }
export interface Review { text: string; date?: string | null; rating?: number | null }
export interface Snapshot {
  restaurant: string
  source_url: string
  fetched_at: string
  rating?: number | null
  review_count?: string | null
  menu_items: MenuItem[]
  deals: Deal[]
  reviews: Review[]
}
export interface ReviewQuote { text: string; source_url: string }
export interface ReviewTheme { restaurant: string; theme: string; count: number; quotes: ReviewQuote[] }
export interface CompetitorProgress { name: string; status: CompetitorStatus; error?: string | null }
export interface RunOut {
  id: number
  business_id: number
  status: RunStatus
  started_at: string
  finished_at?: string | null
  progress: CompetitorProgress[]
  credits_used?: number | null
  message?: string | null
}
export interface Evidence { kind: string; text?: string | null; url: string; label?: string | null }
export interface CompetitorPoint { text: string; evidence: Evidence[] }
export interface CompetitorReport {
  name: string
  source_url: string
  rating?: number | null
  strengths: CompetitorPoint[]
  opportunities: CompetitorPoint[]
}
export interface Action {
  rank: number
  kind: ActionKind
  title: string
  why: string
  evidence: Evidence[]
  confidence: Level
  effort: Level
}
export interface UnavailableCompetitor { name: string; reason: string }
export interface ChangeItem {
  kind: string
  restaurant: string
  description: string
  before?: string | null
  after?: string | null
}
export interface ChangeLog { previous_run_id: number; changes: ChangeItem[] }
export interface ActionBrief {
  run_id: number
  generated_at: string
  actions: Action[]
  unavailable: UnavailableCompetitor[]
  change_log: ChangeLog | null
  prose_available: boolean
  competitor_reports?: CompetitorReport[]
}
