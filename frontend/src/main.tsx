import { useCallback, useEffect, useState, useSyncExternalStore, type FormEvent, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Outlet, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, mockMode, session } from './api'
import { BasketConfirm } from './BasketConfirm'
import { ChangeLog } from './ChangeLog'
import { ThemeToggle } from './ThemeToggle'
import { ManualCompetitorForm } from './ManualCompetitorForm'
import { restaurantLabel, restaurantUrl } from './foodpanda'
import type { ActionBrief, Business, CompetitorPoint, CompetitorEntry, ManualCompetitor, RunOut, ServiceArea } from './types'

function useData<T>(load: () => Promise<T>) {
  const [state, setState] = useState<{ data?: T; error?: string }>({})
  useEffect(() => {
    let active = true
    setState({})
    load().then(
      data => { if (active) setState({ data }) },
      error => { if (active) setState({ error: error.message }) },
    )
    return () => { active = false }
  }, [load])
  return state
}

/** Shows where a long job is: the current stage, a bar (indeterminate when no percentage is known) and the stage list. */
function StageBar({ stages, active, percent }: { stages: string[]; active: number; percent?: number }) {
  return <div className="stagebar" role="status" aria-live="polite">
    <div className="stagebar-head"><strong>{stages[active]}</strong>{percent !== undefined && <span>{Math.round(percent)}%</span>}</div>
    <div className="stagebar-track" data-indeterminate={percent === undefined || undefined}
      role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={percent === undefined ? undefined : Math.round(percent)}>
      <div className="stagebar-fill" style={percent === undefined ? undefined : { width: `${percent}%` }} />
    </div>
    <ol className="stagebar-steps">{stages.map((stage, index) =>
      <li key={stage} data-state={index < active ? 'done' : index === active ? 'active' : 'todo'}>{stage.replace(/…$/, '')}</li>)}</ol>
  </div>
}

function useElapsedStage(running: boolean, startsAtSeconds: number[]) {
  const [seconds, setSeconds] = useState(0)
  useEffect(() => {
    if (!running) { setSeconds(0); return }
    const started = Date.now()
    const timer = window.setInterval(() => setSeconds((Date.now() - started) / 1000), 500)
    return () => window.clearInterval(timer)
  }, [running])
  return Math.max(0, startsAtSeconds.filter(start => seconds >= start).length - 1)
}

const DISCOVERY_STAGES = ['Connecting to Olostep…', 'Reading your menu…', 'Scanning same-tier rivals…']
const RUN_STAGES = ['Connecting to Olostep…', 'Extracting live menus & reviews…', 'Generating action brief…']

function Panel({ title, size = 'standard', children }: {
  title: string
  size?: 'compact' | 'standard' | 'wide'
  children: ReactNode
}) {
  return <section className={`panel panel--${size}`}><h1>{title}</h1>{children}</section>
}

function Notice({ error }: { error?: string }) {
  return error ? <p className="error" role="alert">{error}</p> : null
}

const steps = ['Business', 'Competitors']

function SetupSteps({ current }: { current: number }) {
  return <ol className="setup-steps" aria-label="Setup progress">
    {steps.map((label, index) => <li key={label} aria-current={current === index ? 'step' : undefined}
      data-complete={index < current || undefined}><span aria-hidden="true">{index < current ? '✓' : index + 1}</span>{label}</li>)}
  </ol>
}

function Layout() {
  const token = useSyncExternalStore(session.subscribe, session.get)
  const { data: health } = useData(api.health)
  const { pathname } = useLocation()
  // The Owner's newest Business, so the menu can always lead back to it (reloaded on each page change)
  const loadBusinesses = useCallback(() => (token ? api.businesses() : Promise.resolve([] as Business[])), [token, pathname])
  const { data: businesses } = useData(loadBusinesses)
  const business = businesses?.reduce<Business | undefined>((best, item) => (!best || item.id > best.id ? item : best), undefined)
  return <>
    <header className="site-header"><div className="header-inner">
      <Link className="brand" to="/">
        <span className="brand-mark" aria-hidden="true">R</span>
        <span>RivalBite</span>
      </Link>
      {(mockMode || health?.fixtures_mode) && <span className="badge header-fixture">Fixture preview</span>}
      <nav className="header-actions" aria-label="Workspace">
        {token && business && <>
          <Link className="nav-link" to={`/competitors?business=${business.id}`}>Competitors</Link>
          <Link className="nav-link" to={`/business/${business.id}`}>My business</Link>
          <Link className="nav-link" to={`/setup/${business.id}/basket`}>My prices</Link>
        </>}
        {token && <button className="secondary" onClick={() => session.set(null)}>Log out</button>}
        <ThemeToggle />
      </nav>
    </div></header>
    <main><Outlet /></main>
  </>
}

function Guard() {
  const token = useSyncExternalStore(session.subscribe, session.get)
  return token ? <Outlet /> : <Navigate to="/login" replace />
}

function Auth({ mode }: { mode: 'login' | 'signup' }) {
  const token = useSyncExternalStore(session.subscribe, session.get)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const label = mode === 'login' ? 'Log in' : 'Sign up'

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError('')
    try {
      const response = await api.authenticate(mode, {
        email: String(form.get('email')),
        password: String(form.get('password')),
      })
      session.set(response.access_token)
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }

  if (token) return <Navigate to="/" replace />
  return <div className="auth-layout">
    <aside className="auth-intro">
      <p className="auth-product">RivalBite</p>
      <p className="auth-headline">See how your restaurant compares.</p>
      <p>Compare prices, Deals, and reviews from nearby Lahore restaurants. Each Action links back to its evidence.</p>
    </aside>
    <Panel title={label} size="compact">
    <nav className="auth-toggle" aria-label="Authentication">
      <Link to="/login" aria-current={mode === 'login' ? 'page' : undefined}>Log in</Link>
      <Link to="/signup" aria-current={mode === 'signup' ? 'page' : undefined}>Sign up</Link>
    </nav>
    <form onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="email" required /></label>
      <label>Password<input name="password" type="password" minLength={6}
        autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required /></label>
      <Notice error={error} />
      <button disabled={busy}>{busy ? 'Please wait…' : label}</button>
    </form>
    {mockMode && <p className="preview-note">Preview login <strong>preview@example.com</strong> · <strong>preview123</strong></p>}
  </Panel></div>
}

/** Where a signed-in Owner lands: back to their latest Brief or Run, or into setup if they never finished it. */
function Home() {
  const [target, setTarget] = useState<string>()
  useEffect(() => {
    let active = true
    async function decide() {
      try {
        const businesses = (await api.businesses()).sort((a, b) => b.id - a.id)
        if (!businesses.length) return '/setup'
        for (const business of businesses) {
          const runs = await api.runs(business.id).then(list => (Array.isArray(list) ? list : []), () => [] as RunOut[])
          const newest = [...runs].sort((a, b) => b.id - a.id)
          const running = newest.find(run => run.status === 'queued' || run.status === 'running')
          if (running) return `/run/${running.id}`
          const done = newest.find(run => run.status === 'completed')
          if (done) return `/brief/${done.id}`
        }
        return `/competitors?business=${businesses[0].id}`
      } catch {
        return '/setup'
      }
    }
    void decide().then(path => { if (active) setTarget(path) })
    return () => { active = false }
  }, [])
  return target ? <Navigate to={target} replace /> : <Panel title="Welcome back" size="compact"><p>Loading your workspace…</p></Panel>
}

function Setup({ existing }: { existing?: Business }) {
  const navigate = useNavigate()
  const { data: areas, error: loadError } = useData<ServiceArea[]>(api.areas)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function openExample() {
    const foodpanda_url = 'https://foodpanda.pk/restaurant/xexe/eastern-oven-johar-town'
    setBusy(true)
    setError('')
    try {
      const businesses = await api.businesses()
      const saved = businesses.find(item => item.foodpanda_url === foodpanda_url && item.service_area_id === 'johar-town')
      const business = saved ?? await api.createBusiness({ name: 'Eastern Oven', foodpanda_url, service_area_id: 'johar-town' })
      navigate(`/setup/${business.id}/basket`, { state: { extractMenu: true } }) // preview only: shows the captured prices first
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const name = String(form.get('name')).trim()
    if (!name) { setError('Enter a Business name.'); return }
    if (!String(form.get('website')).trim() && !String(form.get('foodpanda')).trim()) {
      setError('Add your Foodpanda link or your website so we can read your menu prices.')
      return
    }
    setBusy(true)
    setError('')
    try {
      const data = {
        name,
        website: String(form.get('website')).trim() || null,
        foodpanda_url: String(form.get('foodpanda')).trim() || null,
        service_area_id: String(form.get('area')),
      }
      if (existing) {
        await api.updateBusiness(existing.id, data)
        const changed = data.name !== existing.name || data.website !== existing.website
          || data.foodpanda_url !== existing.foodpanda_url || data.service_area_id !== existing.service_area_id
        navigate(changed ? `/competitors?business=${existing.id}` : '/') // a different business has different rivals
        return
      }
      const business = await api.createBusiness(data)
      navigate(`/competitors?business=${business.id}`)
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <Panel title={existing ? 'Your business' : 'Business setup'}>
    {!existing && <SetupSteps current={0} />}
    {mockMode && !existing && <aside className="example-card">
      <div><strong>Try the Eastern Oven example</strong><p>Review captured prices from a Johar Town restaurant.</p></div>
      <button className="secondary" type="button" onClick={() => void openExample()} disabled={busy}>Use example</button>
    </aside>}
    <form onSubmit={submit}>
      <fieldset><legend>Business details</legend>
      <label>Business name<input name="name" defaultValue={existing?.name} placeholder={mockMode ? 'Eastern Oven' : undefined} required /></label>
      <label>Website<input name="website" type="url" defaultValue={existing?.website ?? ''} placeholder="https://example.com" /></label>
      <label>Foodpanda URL (recommended)<input name="foodpanda" type="url" defaultValue={existing?.foodpanda_url ?? ''} placeholder="https://foodpanda.pk/restaurant/…" /></label>
      <p className="row-note">Add at least one. We read your own menu prices from it, so you do not type them.</p>
      </fieldset>
      <fieldset><legend>Service Area</legend>
      <label>Service Area<select key={areas ? 'ready' : 'loading'} name="area" required defaultValue={existing?.service_area_id ?? ''} disabled={!areas}>
        <option value="" disabled>{areas ? 'Choose a Service Area' : 'Loading…'}</option>
        {areas?.map(area => <option key={area.id} value={area.id}>{area.name}</option>)}
      </select></label>
      </fieldset>
      <Notice error={loadError || error} />
      <button disabled={busy || !areas?.length}>{busy ? 'Saving…' : existing ? 'Save changes' : 'Continue to Competitors'}</button>
      {existing && <p><Link to="/">Back</Link></p>}
    </form>
  </Panel>
}

function Competitors() {
  const [params] = useSearchParams()
  const id = Number(params.get('business'))
  return Number.isSafeInteger(id) && id > 0 ? <CompetitorSet key={id} id={id} /> : <Navigate to="/setup" replace />
}

function competitorKey(item: CompetitorEntry) {
  return 'manual_id' in item ? item.manual_id : item.foodpanda_url
}

function CompetitorSet({ id }: { id: number }) {
  const navigate = useNavigate()
  const [competitors, setCompetitors] = useState<CompetitorEntry[]>([])
  const [manual, setManual] = useState<ManualCompetitor | null | undefined>()
  const [url, setUrl] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState<'load' | 'discover' | 'save' | 'start'>('load')
  const [working, setWorking] = useState(true)
  const [searched, setSearched] = useState(false)
  const [saved, setSaved] = useState(false)
  const included = competitors.filter(item => item.included)
  const discoveryStage = useElapsedStage(working && busy === 'discover', [0, 4, 14])

  useEffect(() => {
    let active = true
    let discovering = false
    api.competitors(id).then(
      result => {
        if (!active) return
        setCompetitors(result)
        if (!result.length) { discovering = true; void update('discover') } // first visit: propose same-category rivals right away
      },
      error => { if (active) setError(error.message) },
    ).finally(() => { if (active && !discovering) setWorking(false) })
    return () => { active = false }
  }, [id])

  async function update(action: 'discover' | 'save' | 'start') {
    setBusy(action)
    setWorking(true)
    setError('')
    setSaved(false)
    try {
      if (action === 'discover') {
        const found = await api.discover(id)
        const available = 5 - included.length
        const existing = new Set(competitors.map(competitorKey))
        setCompetitors([...competitors, ...found.filter(item => !existing.has(competitorKey(item))).slice(0, available)])
        setSearched(true)
      } else {
        const updated = await api.saveCompetitors(id, included)
        setCompetitors(updated)
        setSaved(true)
        if (action === 'start') {
          const run = await api.startRun(id)
          navigate(`/run/${run.id}`)
        }
      }
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setWorking(false)
    }
  }

  function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError('')
    setSaved(false)
    const canonical = restaurantUrl(url)
    if (!canonical) { setError('Enter a Foodpanda restaurant URL.'); return }
    const existing = competitors.find(item => 'foodpanda_url' in item && restaurantUrl(item.foodpanda_url) === canonical)
    if (existing?.included) { setError('This Competitor is already included.'); return }
    if (included.length >= 5) { setError('Include up to five Competitors.'); return }
    setCompetitors(existing
      ? competitors.map(item => item === existing ? { ...item, included: true } : item)
      : [...competitors, { name: restaurantLabel(canonical), foodpanda_url: canonical, included: true }])
    setUrl('')
  }

  function saveManual(entry: ManualCompetitor) {
    const existing = competitors.find(item => competitorKey(item) === entry.manual_id)
    if (!existing && included.length >= 5) return 'Include up to five Competitors.'
    if (competitors.some(item => item !== existing && item.name.toLowerCase() === entry.name.toLowerCase())) {
      return 'A Competitor with this name is already in the set.'
    }
    setCompetitors(existing ? competitors.map(item => item === existing ? entry : item) : [...competitors, entry])
    setSaved(false)
    setManual(undefined)
  }

  return <Panel title="Competitor Set" size="wide">
    <SetupSteps current={1} />
    <p className="intro">Choose two to five nearby restaurants to compare with your Business.</p>
    <Notice error={error} />
    {working && busy === 'discover'
      ? <StageBar stages={DISCOVERY_STAGES} active={discoveryStage} />
      : working && <p role="status" className="state-note">{{
        load: 'Loading Competitor Set…', discover: 'Finding Competitors…',
        save: 'Saving Competitor Set…', start: 'Starting Run…',
      }[busy]}</p>}
    {saved && !working && <p role="status" className="state-note">Competitor Set saved.</p>}
    {searched && !competitors.length && !working && <p className="state-note">No Competitors were found. You can add one below.</p>}
    {!!competitors.length && <>
      <p className="section-label">{included.length} of 5 included</p>
      <ul className="rows competitor-rows">{competitors.map(competitor => <li key={competitorKey(competitor)}>
        <div>
          <strong>{competitor.name}</strong>
          {'manual_id' in competitor ? <p className="row-note">Manual Basket · {competitor.prices.length} {competitor.prices.length === 1 ? 'price' : 'prices'}</p> : <>
          {competitor.rating != null && <span className="rating">{competitor.rating.toFixed(1)} / 5{competitor.review_count && ` · ${competitor.review_count} reviews`}</span>}
          {competitor.similarity_reason
            ? <p className="row-note"><span className="badge threat">Olostep Threat Match</span> {competitor.similarity_reason}</p>
            : <p className="row-note">Listed on Foodpanda</p>}
          <Source url={competitor.foodpanda_url} />
          </>}
        </div>
        <div className="competitor-controls">
        <label className="check-choice">
          <input type="checkbox" checked={competitor.included}
            disabled={working || (!competitor.included && included.length >= 5)}
            aria-label={`Include ${competitor.name}`}
            onChange={event => {
              const checked = event.target.checked
              setSaved(false)
              setCompetitors(items => items.map(item => competitorKey(item) === competitorKey(competitor)
                ? { ...item, included: checked } : item))
            }} />
          {competitor.included ? 'Included' : 'Excluded'}
        </label>
        {'manual_id' in competitor && <button type="button" className="secondary" disabled={working}
          onClick={() => setManual(competitor)}>Edit prices</button>}
        <button type="button" className="secondary" disabled={working} aria-label={`Remove ${competitor.name}`}
          onClick={() => {
            setSaved(false)
            setManual(undefined)
            setCompetitors(items => items.filter(item => competitorKey(item) !== competitorKey(competitor)))
          }}>Remove</button>
        </div>
      </li>)}</ul>
    </>}
    {!competitors.some(item => 'foodpanda_url' in item) && <button type="button" onClick={() => void update('discover')} disabled={working || included.length >= 5}>Discover Competitors</button>}
    <form className="add-competitor" onSubmit={add} noValidate>
      <label>Foodpanda restaurant URL<input value={url} onChange={event => setUrl(event.target.value)} type="url"
        placeholder="https://foodpanda.pk/restaurant/…" /></label>
      <button className="secondary" disabled={working || !url.trim() || included.length >= 5}>Add Competitor</button>
    </form>
    {mockMode && manual === undefined && <button type="button" className="secondary add-manual" disabled={working || included.length >= 5}
      onClick={() => setManual(null)}>Add without Foodpanda</button>}
    {mockMode && manual !== undefined && <ManualCompetitorForm key={manual?.manual_id ?? 'new'}
      entry={manual} onSave={saveManual} onCancel={() => setManual(undefined)} />}
    <div className="page-actions">
      <div>
        <button className="secondary" disabled={working || manual !== undefined} onClick={() => void update('save')}>Save set</button>
        <button disabled={working || included.length < 2 || manual !== undefined} onClick={() => void update('start')}>Start Run</button>
      </div>
    </div>
  </Panel>
}

function RunProgress({ id }: { id: number }) {
  const navigate = useNavigate()
  const [run, setRun] = useState<RunOut>()
  const [error, setError] = useState('')
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    let active = true
    let timer: number | undefined
    async function poll() {
      try {
        const result = await api.run(id)
        if (!active) return
        setRun(result)
        if (result.status === 'completed') navigate(`/brief/${id}`, { replace: true })
        if (result.status === 'queued' || result.status === 'running') timer = window.setTimeout(poll, 2000)
      } catch (error) {
        if (active) setError((error as Error).message)
      }
    }
    void poll()
    return () => { active = false; window.clearTimeout(timer) }
  }, [id, navigate, attempt])

  const terminalError = run?.status === 'failed' || run?.status === 'insufficient_data'
  const completed = run?.progress.filter(item => item.status === 'done' || item.status === 'failed').length ?? 0
  const total = run?.progress.length ?? 0
  // Stage and percentage come from the Run's real per-competitor status, not from a timer.
  const runStage = !run || run.status === 'queued' ? 0 : completed < total ? 1 : 2
  const runPercent = runStage === 0 ? 3 : runStage === 1 ? 5 + 70 * (completed / Math.max(total, 1)) : 85
  const statuses = { pending: 'Waiting', scraping: 'Collecting', done: 'Collected', failed: 'Unavailable' }
  const runLabels = {
    queued: 'Queued', running: 'Collecting and analysing', completed: 'Completed',
    failed: 'Run failed', insufficient_data: 'Not enough data',
  }
  return <Panel title="Run progress">
    <Notice error={error || (terminalError ? run.message || 'The Run could not produce an Action Brief.' : undefined)} />
    {error && <button onClick={() => { setError(''); setAttempt(attempt + 1) }}>Retry status check</button>}
    {terminalError && <Link to={`/competitors?business=${run.business_id}`}>Back to Competitor Set</Link>}
    <div className="run-summary">
    {run && !terminalError && !error
      ? <StageBar stages={RUN_STAGES} active={runStage} percent={runPercent} />
      : <div className="run-caption" role="status">
        <strong>{error ? 'Status check failed' : run ? runLabels[run.status] : 'Loading Run…'}</strong>
        {!!run?.progress.length && <span>{completed} of {run.progress.length} checked</span>}
      </div>}
    {!!run?.progress.length && <p className="row-note">{completed} of {run.progress.length} competitors checked</p>}
    </div>
    <ul className="rows">{run?.progress.map(item => <li key={item.name}>
      <div><strong>{item.name}</strong>{item.error && <p className="row-note">{item.error}</p>}</div>
      <span className="badge status" data-status={item.status}>{statuses[item.status]}</span>
    </li>)}</ul>
  </Panel>
}

function Source({ url, label = 'Open Foodpanda source' }: { url: string; label?: string }) {
  if (!/^https?:\/\//i.test(url)) return null
  return <a href={url} target="_blank" rel="noreferrer">{label} <span aria-hidden="true">↗</span></a>
}

function PointList({ title, tone, points, empty }: { title: string; tone: 'threat' | 'opening'; points: CompetitorPoint[]; empty: string }) {
  return <div className="report-list" data-tone={tone}>
    <h4>{title}</h4>
    {points.length ? <ul>{points.map((point, index) => <li key={index}>
      <p>{point.text}</p>
      <details><summary>Evidence ({point.evidence.length})</summary>{point.evidence.map((entry, i) => <div className="evidence-entry" key={i}>
        {entry.label && <small className="evidence-label">{entry.label}</small>}
        {entry.text && (entry.kind === 'quote' ? <blockquote>{entry.text}</blockquote> : <p>{entry.text}</p>)}
        <Source url={entry.url} />
      </div>)}</details>
    </li>)}</ul> : <p className="row-note">{empty}</p>}
  </div>
}

function Brief({ id }: { id: number }) {
  const navigate = useNavigate()
  const [brief, setBrief] = useState<ActionBrief>()
  const { data: run, error: runError } = useData(useCallback(() => api.run(id), [id]))
  const [error, setError] = useState('')
  const [starting, setStarting] = useState(false)
  useEffect(() => {
    let active = true
    api.brief(id).then(
      result => { if (active) setBrief(result) },
      error => { if (active) setError(error.message) },
    )
    return () => { active = false }
  }, [id])

  async function rerun() {
    if (!run || starting) return
    setStarting(true)
    setError('')
    try {
      const next = await api.startRun(run.business_id)
      navigate(`/run/${next.id}`)
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setStarting(false)
    }
  }

  return <Panel title="Action Brief" size="wide">
    <Notice error={error || runError} />
    {!brief && !error && <p role="status" className="state-note">Loading Action Brief…</p>}
    {mockMode && brief && <p className="brief-note">This preview uses saved Foodpanda captures and any prices you entered.</p>}
    {run?.credits_used != null && <p className="brief-note">Olostep credits used · {run.credits_used.toLocaleString('en-PK')}</p>}
    {brief && !brief.prose_available && <p className="brief-note" role="status">This Brief shows the available facts and evidence.</p>}
    {brief?.change_log && <ChangeLog key={brief.change_log.previous_run_id} log={brief.change_log} />}
    {brief && <ol className="actions">{brief.actions.map(action => <li key={action.rank} value={action.rank}>
      <h2>{action.title}</h2><p>{action.why}</p>
      <div className="labels"><span className="badge">Confidence · {action.confidence}</span><span className="badge">Effort · {action.effort}</span></div>
      <details open={action.rank === 1}><summary>Evidence ({action.evidence.length})</summary>{action.evidence.map((entry, index) => <div className="evidence-entry" key={index}>
        {entry.label && <small className="evidence-label">{entry.label}</small>}
        {entry.text && (entry.kind === 'quote' ? <blockquote>{entry.text}</blockquote> : <p>{entry.text}</p>)}
        {entry.kind !== 'manual' && <Source url={entry.url} />}
      </div>)}</details>
    </li>)}</ol>}
    {!!brief?.competitor_reports?.length && <section className="reports" aria-labelledby="reports-title">
      <h2 id="reports-title">Competitor reports</h2>
      <p className="row-note">One report per competitor: what they do better than you, and where you have an opening.</p>
      {brief.competitor_reports.map(report => <article className="report" key={report.name}>
        <header>
          <h3>{report.name}</h3>
          {report.rating != null && <span className="badge">Foodpanda rating · {report.rating}</span>}
          <Source url={report.source_url} />
        </header>
        <div className={`report-columns${report.opportunities.length ? '' : ' single'}`}>
          <PointList title="Doing better than you" tone="threat" points={report.strengths} empty="No clear strength found in the data we collected." />
          {report.opportunities.length > 0 && <PointList title="Your opportunity" tone="opening" points={report.opportunities} empty="" />}
        </div>
      </article>)}
    </section>}
    {!!brief?.unavailable.length && <aside className="unavailable">
      <h2>Data unavailable</h2>
      <ul>{brief.unavailable.map(item => <li key={item.name}><strong>{item.name}</strong> · {item.reason}</li>)}</ul>
    </aside>}
    <div className="page-actions">
      <Link to={run ? `/competitors?business=${run.business_id}` : '/setup'}>
        {run ? 'Back to Competitor Set' : 'Back to Business setup'}
      </Link>
      {brief && <button onClick={() => void rerun()} disabled={!run || starting}>{starting ? 'Starting…' : 'Run again'}</button>}
    </div>
  </Panel>
}

function RunRoute({ brief = false }: { brief?: boolean }) {
  const id = Number(useParams().id)
  if (!Number.isSafeInteger(id) || id < 1) return <Navigate to="/setup" replace />
  return brief ? <Brief key={id} id={id} /> : <RunProgress key={id} id={id} />
}

function BusinessEdit() {
  const id = Number(useParams().id)
  const load = useCallback(() => api.businesses(), [])
  const { data, error } = useData(load)
  if (!Number.isSafeInteger(id) || id < 1) return <Navigate to="/" replace />
  if (error) return <Panel title="Your business"><Notice error={error} /></Panel>
  if (!data) return <Panel title="Your business"><p role="status" className="state-note">Loading…</p></Panel>
  const business = data.find(item => item.id === id)
  return business ? <Setup key={business.id} existing={business} /> : <Navigate to="/" replace />
}

function BasketRoute() {
  const id = Number(useParams().id)
  const extractMenu = useLocation().state?.extractMenu === true
  if (!Number.isSafeInteger(id) || id < 1) return <Navigate to="/setup" replace />
  return <Panel title="Your menu prices" size="wide">
    <BasketConfirm key={id} businessId={id} extractMenu={extractMenu} />
  </Panel>
}

createRoot(document.getElementById('root')!).render(
  <BrowserRouter><Routes><Route element={<Layout />}>
    <Route path="/login" element={<Auth key="login" mode="login" />} />
    <Route path="/signup" element={<Auth key="signup" mode="signup" />} />
    <Route element={<Guard />}>
      <Route path="/setup" element={<Setup />} />
      <Route path="/setup/:id/basket" element={<BasketRoute />} />
      <Route path="/business/:id" element={<BusinessEdit />} />
      <Route path="/competitors" element={<Competitors />} />
      <Route path="/run/:id" element={<RunRoute />} />
      <Route path="/brief/:id" element={<RunRoute brief />} />
      <Route path="/" element={<Home />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Route>
  </Route></Routes></BrowserRouter>,
)
