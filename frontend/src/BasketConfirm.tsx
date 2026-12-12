import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { api } from './api'
import type { BasketItem, BasketPrice } from './types'

const sourceLabels = { foodpanda: 'Foodpanda', website: 'Website', manual: 'Manual' }

export function BasketConfirm({ businessId }: { businessId: number }) {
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
        const [business, basket, saved] = await Promise.all([
          api.business(businessId), api.basket(), api.basketPrices(businessId),
        ])
        let found = saved
        if (!saved.length && (business.foodpanda_url || business.website)) {
          try {
            found = await api.extractBasket(businessId)
          } catch {
            if (active) setExtractionError('Menu prices could not be extracted. You can enter them below.')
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
  }, [businessId, attempt])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    const missing = items.filter(item => !Number.isSafeInteger(Number(values[item.id])) || Number(values[item.id]) <= 0)
    if (missing.length) {
      setError(`Enter a whole PKR price greater than zero for ${missing.map(item => item.label).join(', ')}.`)
      return
    }
    setSaving(true)
    try {
      await api.saveBasket(businessId, {
        prices: items.map(item => {
          const original = prices.find(price => price.basket_item_id === item.id)
          const value = Number(values[item.id])
          return original?.price_pkr === value ? original : {
            basket_item_id: item.id, price_pkr: value, source: 'manual', is_minimum: false,
          }
        }),
      })
      navigate(`/competitors?business=${businessId}`)
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setSaving(false)
    }
  }

  if (loading) return <p role="status">Loading Basket prices…</p>
  if (!items.length) return <>
    <p role="alert" className="error">{error || 'The Basket is unavailable.'}</p>
    <button onClick={() => { setLoading(true); setError(''); setAttempt(attempt + 1) }}>Retry</button>
  </>
  return <>
    <p>Check each price in PKR and fill in any missing values.</p>
    {extractionError && <p role="status">{extractionError}</p>}
    <form onSubmit={save} noValidate>
      <table className="basket-table">
        <thead><tr><th scope="col">Basket Item</th><th scope="col">Price (PKR)</th></tr></thead>
        <tbody>{items.map(item => {
          const original = prices.find(price => price.basket_item_id === item.id)
          const value = values[item.id] ?? ''
          const source = value && original?.price_pkr === Number(value) ? original.source : 'manual'
          return <tr key={item.id}>
            <th scope="row"><label htmlFor={`price-${item.id}`}>{item.label}</label></th>
            <td>
              <input id={`price-${item.id}`} type="number" min="1" step="1" inputMode="numeric" required
                placeholder="Enter price" value={value} disabled={saving}
                aria-describedby={`source-${item.id}`}
                onChange={event => setValues({ ...values, [item.id]: event.target.value })} />
              <span id={`source-${item.id}`} className={`badge${value ? '' : ' badge--missing'}`}>
                {value ? sourceLabels[source] : 'Missing'}
                {value && original?.price_pkr === Number(value) && original.is_minimum ? ' · From price' : ''}
              </span>
            </td>
          </tr>
        })}</tbody>
      </table>
      {error && <p role="alert" className="error">{error}</p>}
      <button disabled={saving}>{saving ? 'Saving…' : 'Save Basket prices'}</button>
    </form>
    <p><Link to="/setup">Back to Business setup</Link></p>
  </>
}
