import { useEffect, useState, type FormEvent } from 'react'
import { api } from './api'
import type { BasketItem, ManualCompetitor } from './types'

export function ManualCompetitorForm({ entry, onSave, onCancel }: {
  entry: ManualCompetitor | null
  onSave: (entry: ManualCompetitor) => string | undefined
  onCancel: () => void
}) {
  const [items, setItems] = useState<BasketItem[]>()
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    api.basket().then(
      items => { if (active) setItems(items) },
      error => { if (active) setLoadError(error.message) },
    )
    return () => { active = false }
  }, [attempt])

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const name = String(data.get('name')).trim()
    if (!name) { setError('Enter a restaurant name.'); return }
    const prices = (items ?? []).flatMap(item => {
      const value = String(data.get(item.id) ?? '').trim()
      return value ? [{ basket_item_id: item.id, price_pkr: Number(value), source: 'manual' as const, is_minimum: false }] : []
    })
    if (prices.some(item => !Number.isSafeInteger(item.price_pkr) || item.price_pkr <= 0)) {
      setError('Enter prices as positive whole amounts in PKR.')
      return
    }
    if (!prices.length) { setError('Enter at least one price for this Competitor.'); return }
    setError(onSave({
      manual_id: entry?.manual_id ?? crypto.randomUUID(), name, prices, included: entry?.included ?? true,
    }) ?? '')
  }

  return <section className="manual-competitor" aria-labelledby="manual-title">
    <h2 id="manual-title">{entry ? 'Edit Competitor prices' : 'Add a Competitor manually'}</h2>
    <p>Enter prices in PKR for any Basket Items you know. Leave the others blank.</p>
    {loadError && <>
      <p role="alert" className="error">{loadError}</p>
      <button type="button" className="secondary" onClick={() => { setLoadError(''); setAttempt(attempt + 1) }}>Retry loading Basket</button>
    </>}
    {!items && !loadError && <p role="status" className="state-note">Loading Basket Items…</p>}
    <form onSubmit={submit} noValidate>
      <label>Restaurant name<input name="name" defaultValue={entry?.name} required /></label>
      <div className="manual-prices">
        {items?.map(item => <label key={item.id}>{item.label}
          <input name={item.id} type="number" inputMode="numeric" min="1" step="1" placeholder="Optional"
            defaultValue={entry?.prices.find(price => price.basket_item_id === item.id)?.price_pkr ?? ''} />
        </label>)}
      </div>
      {error && <p role="alert" className="error">{error}</p>}
      <div className="page-actions">
        <button type="button" className="secondary" onClick={onCancel}>Cancel</button>
        <button disabled={!items?.length}>Keep Competitor</button>
      </div>
    </form>
  </section>
}
