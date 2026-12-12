import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from './api'
import type { BasketItem, BasketPrice } from './types'

const sourceLabels = { foodpanda: 'Foodpanda', website: 'Website', manual: 'Manual' }
const categories = [
  ['Pizza', /pizza/i],
  ['Burgers', /burger/i],
  ['Pasta', /pasta|lasagna/i],
  ['Wraps & sandwiches', /wrap|shawarma|roll|sandwich/i],
  ['Fried chicken', /fried chicken|tender|nugget|wing/i],
  ['Sides', /fries|garlic bread|onion rings/i],
  ['Drinks', /drink|water|milkshake/i],
  ['Desserts', /brownie|ice cream/i],
  ['Deals', /deal/i],
] as const

function groupItems(items: BasketItem[]) {
  const groups = new Map<string, BasketItem[]>(categories.map(([category]) => [category, []]))
  groups.set('Other items', [])
  for (const item of items) {
    const category = /deal/i.test(item.label) ? 'Deals' : categories.find(([, pattern]) => pattern.test(item.label))?.[0]
    groups.get(category ?? 'Other items')?.push(item)
  }
  return Array.from(groups).filter(([, entries]) => entries.length)
}

export function BasketConfirm({ businessId, extractMenu }: { businessId: number; extractMenu: boolean }) {
  const navigate = useNavigate()
  const [items, setItems] = useState<BasketItem[]>([])
  const [prices, setPrices] = useState<BasketPrice[]>([])
  const [values, setValues] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [extractionError, setExtractionError] = useState('')
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    async function load() {
      try {
        const [basket, saved] = await Promise.all([api.basket(), api.basketPrices(businessId)])
        let found = saved
        if (!saved.length && extractMenu) {
          try {
            found = await api.extractBasket(businessId)
            if (active && !found.some(price => price.price_pkr !== null)) {
              setExtractionError('No menu prices were found. You can enter any prices below.')
            }
          } catch {
            if (active) setExtractionError('Menu prices could not be extracted. You can enter any prices below.')
          }
        }
        if (!active) return
        setItems(basket)
        setPrices(found)
        setValues(Object.fromEntries(found.map(price => [
          price.basket_item_id, price.price_pkr === null ? '' : String(price.price_pkr),
        ])))
      } catch (error) {
        if (active) setError((error as Error).message)
      } finally {
        if (active) setLoading(false)
      }
    }
    void load()
    return () => { active = false }
  }, [businessId, extractMenu, attempt])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    const entered = items.filter(item => (values[item.id] ?? '') !== '')
    const invalid = entered.filter(item => !Number.isSafeInteger(Number(values[item.id])) || Number(values[item.id]) <= 0)
    if (invalid.length) {
      setError(`Enter a whole PKR price greater than zero for ${invalid.map(item => item.label).join(', ')}.`)
      return
    }
    setSaving(true)
    try {
      await api.saveBasket(businessId, {
        prices: entered.map(item => {
          const original = prices.find(price => price.basket_item_id === item.id)
          const value = Number(values[item.id])
          return original?.price_pkr === value ? original : {
            basket_item_id: item.id, price_pkr: value, source: 'manual', is_minimum: false,
          }
        }),
      })
      navigate(`/competitors?business=${businessId}`, { replace: true })
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) return <p role="status" className="state-note">Loading Basket prices…</p>
  if (!items.length) return <>
    <p role="alert" className="error">{error || 'The Basket is unavailable.'}</p>
    <button onClick={() => { setLoading(true); setError(''); setAttempt(attempt + 1) }}>Retry</button>
  </>
  return <>
    <div className="basket-overview">
      <p className="intro">Enter prices in PKR for the items you sell. Every price is optional.</p>
      <span className="badge" role="status">{items.filter(item => values[item.id]).length} of {items.length} priced</span>
    </div>
    <nav className="basket-nav" aria-label="Basket categories">
      {groupItems(items).map(([category], index) => <a key={category} href={`#basket-category-${index}`}>{category}</a>)}
    </nav>
    {extractionError && <p role="status" className="state-note">{extractionError}</p>}
    <form onSubmit={save} noValidate>
      <table className="basket-table">
        <thead><tr><th scope="col">Basket Item</th><th scope="col">Price (PKR)</th></tr></thead>
        {groupItems(items).map(([category, entries], index) => <tbody key={category}>
        <tr className="category-heading"><th scope="rowgroup" colSpan={2} id={`basket-category-${index}`}>{category}</th></tr>
        {entries.map(item => {
          const original = prices.find(price => price.basket_item_id === item.id)
          const value = values[item.id] ?? ''
          const source = value && original?.price_pkr === Number(value) ? original.source : 'manual'
          return <tr key={item.id}>
            <th scope="row"><label htmlFor={`price-${item.id}`}>{item.label}</label></th>
            <td>
              <input id={`price-${item.id}`} type="number" min="1" step="1" inputMode="numeric"
                placeholder="Optional" value={value} disabled={saving}
                aria-describedby={value ? `source-${item.id}` : undefined}
                onChange={event => {
                  const price = event.target.value
                  setValues(current => ({ ...current, [item.id]: price }))
                }} />
              {value && <span id={`source-${item.id}`} className="badge">
                {sourceLabels[source]}
                {value && original?.price_pkr === Number(value) && original.is_minimum ? ' · From price' : ''}
              </span>}
            </td>
          </tr>
        })}</tbody>)}
      </table>
      {error && <p role="alert" className="error">{error}</p>}
      <button disabled={saving}>{saving ? 'Saving…' : 'Save Basket prices'}</button>
    </form>
    <p><Link to="/setup">Back to Business setup</Link></p>
  </>
}
