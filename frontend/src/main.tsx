import { useEffect, useState, useSyncExternalStore, type FormEvent, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Outlet, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from 'react-router-dom'
import { api, mockMode, session } from './api'
import { BasketConfirm } from './BasketConfirm'
import type { ActionBrief, Competitor, RunOut, ServiceArea } from './types'
import './style.css'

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

function Layout() {
  const token = useSyncExternalStore(session.subscribe, session.get)
  return <>
    <header><div className="header-inner">
      <Link className="brand" to="/">
        <span className="brand-mark" aria-hidden="true">R</span>
        <span>RivalBite</span>
      </Link>
      <div className="header-actions">
        {mockMode && <span className="badge">Fixture preview</span>}
        {token && <button className="secondary" onClick={() => session.set(null)}>Log out</button>}
      </div>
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

  if (token) return <Navigate to="/setup" replace />
  return <Panel title={label} size="compact">
    <nav className="auth-toggle" aria-label="Authentication">
      <Link to="/login" aria-current={mode === 'login' ? 'page' : undefined}>Log in</Link>
      <Link to="/signup" aria-current={mode === 'signup' ? 'page' : undefined}>Sign up</Link>
    </nav>
    {mockMode && <p>Use a sample email. Preview login is <strong>preview@example.com</strong> with password <strong>preview123</strong>.</p>}
    <form onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="email" required /></label>
      <label>Password<input name="password" type="password" minLength={6}
        autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required /></label>
      <Notice error={error} />
      <button disabled={busy}>{busy ? 'Please wait…' : label}</button>
    </form>
  </Panel>
}

function Setup() {
  const navigate = useNavigate()
  const { data: areas, error: loadError } = useData<ServiceArea[]>(api.areas)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const name = String(form.get('name')).trim()
    if (!name) { setError('Enter a Business name.'); return }
    setBusy(true)
    setError('')
    try {
      const business = await api.createBusiness({
        name,
        website: String(form.get('website')).trim() || null,
        foodpanda_url: String(form.get('foodpanda')).trim() || null,
        service_area_id: String(form.get('area')),
      })
      navigate(`/setup/${business.id}/basket`, { state: { extractMenu: true } })
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return <Panel title="Business setup">
    <form onSubmit={submit}>
      <label>Business name<input name="name" placeholder={mockMode ? 'Eastern Oven' : undefined} required /></label>
      <label>Website (optional)<input name="website" type="url" placeholder="https://example.com" /></label>
      <label>Foodpanda URL (optional)<input name="foodpanda" type="url" placeholder="https://foodpanda.pk/restaurant/…" /></label>
      <label>Service Area<select name="area" required defaultValue="" disabled={!areas}>
        <option value="" disabled>{areas ? 'Choose a Service Area' : 'Loading…'}</option>
        {areas?.map(area => <option key={area.id} value={area.id}>{area.name}</option>)}
      </select></label>
      <Notice error={loadError || error} />
      <button disabled={busy || !areas?.length}>{busy ? 'Saving…' : 'Continue to Basket'}</button>
    </form>
  </Panel>
}

function Competitors() {
  const [params] = useSearchParams()
  const id = Number(params.get('business'))
  return Number.isSafeInteger(id) && id > 0 ? <CompetitorSet key={id} id={id} /> : <Navigate to="/setup" replace />
}

function CompetitorSet({ id }: { id: number }) {
  const navigate = useNavigate()
  const [competitors, setCompetitors] = useState<Competitor[]>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function discover() {
    setBusy(true)
    setError('')
    try {
      setCompetitors(await api.discover(id))
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }

  async function start() {
    setBusy(true)
    setError('')
    try {
      const run = await api.startRun(id)
      navigate(`/run/${run.id}`)
    } catch (error) {
      setError((error as Error).message)
    } finally {
      setBusy(false)
    }
  }
  return <Panel title="Competitor Set">
    <Notice error={error} />
    {competitors?.length ? <>
      <ul className="rows">{competitors.map(competitor => <li key={competitor.foodpanda_url}>
        <div>
          <strong>{competitor.name}</strong>
          {competitor.similarity_reason && <p className="row-note">{competitor.similarity_reason}</p>}
        </div>
        <Source url={competitor.foodpanda_url} />
      </li>)}</ul>
      <button disabled={busy} onClick={start}>{busy ? 'Starting…' : 'Start Run'}</button>
    </> : <>
      {competitors && <p>No Competitors were found.</p>}
      <button disabled={busy} onClick={discover}>{busy ? 'Finding Competitors…' : 'Discover Competitors'}</button>
    </>}
    <p><Link to={`/setup/${id}/basket`}>Back to Basket prices</Link></p>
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
  const completed = run?.progress.filter(item => item.status === 'done').length ?? 0
  return <Panel title="Run progress">
    <Notice error={error || (terminalError ? run.message || 'The Run could not produce an Action Brief.' : undefined)} />
    {error && <button onClick={() => { setError(''); setAttempt(attempt + 1) }}>Retry status check</button>}
    {terminalError && <Link to={`/competitors?business=${run.business_id}`}>Back to Competitor Set</Link>}
    <p className="progress-caption" role="status">{run ? `${completed} of ${run.progress.length} complete` : 'Loading Run…'}</p>
    {!!run?.progress.length && <progress aria-label="Competitors complete" value={completed} max={run.progress.length} />}
    <ul className="rows">{run?.progress.map(item => <li key={item.name}>
      <div><strong>{item.name}</strong>{item.error && <p className="row-note">{item.error}</p>}</div>
      <span className="badge status" data-status={item.status}>{item.status}</span>
    </li>)}</ul>
  </Panel>
}

function Source({ url }: { url: string }) {
  if (!/^https?:\/\//i.test(url)) return null
  return <a href={url} target="_blank" rel="noreferrer">Open Foodpanda source <span aria-hidden="true">↗</span></a>
}

function Brief({ id }: { id: number }) {
  const [brief, setBrief] = useState<ActionBrief>()
  const [error, setError] = useState('')
  useEffect(() => {
    let active = true
    api.brief(id).then(
      result => { if (active) setBrief(result) },
      error => { if (active) setError(error.message) },
    )
    return () => { active = false }
  }, [id])

  return <Panel title="Action Brief" size="wide">
    <Notice error={error} />
    {!brief && !error && <p role="status">Loading Action Brief…</p>}
    {mockMode && brief && <p className="brief-note">Sample Actions using captured Foodpanda data.</p>}
    {brief && <ol className="actions">{brief.actions.map(action => <li key={action.rank}>
      <h2>{action.title}</h2><p>{action.why}</p>
      <div className="labels"><span className="badge">Confidence · {action.confidence}</span><span className="badge">Effort · {action.effort}</span></div>
      <details><summary>Evidence</summary>{action.evidence.map((entry, index) => <div key={index}>
        {entry.text && (entry.kind === 'quote' ? <blockquote>{entry.text}</blockquote> : <p>{entry.text}</p>)}
        <Source url={entry.url} />
      </div>)}</details>
    </li>)}</ol>}
    <Link to="/setup">Back to Business setup</Link>
  </Panel>
}

function RunRoute({ brief = false }: { brief?: boolean }) {
  const id = Number(useParams().id)
  if (!Number.isSafeInteger(id) || id < 1) return <Navigate to="/setup" replace />
  return brief ? <Brief key={id} id={id} /> : <RunProgress key={id} id={id} />
}

function BasketRoute() {
  const id = Number(useParams().id)
  const extractMenu = useLocation().state?.extractMenu === true
  if (!Number.isSafeInteger(id) || id < 1) return <Navigate to="/setup" replace />
  return <Panel title="Confirm Basket prices"><BasketConfirm key={id} businessId={id} extractMenu={extractMenu} /></Panel>
}

createRoot(document.getElementById('root')!).render(
  <BrowserRouter><Routes><Route element={<Layout />}>
    <Route path="/login" element={<Auth key="login" mode="login" />} />
    <Route path="/signup" element={<Auth key="signup" mode="signup" />} />
    <Route element={<Guard />}>
      <Route path="/setup" element={<Setup />} />
      <Route path="/setup/:id/basket" element={<BasketRoute />} />
      <Route path="/competitors" element={<Competitors />} />
      <Route path="/run/:id" element={<RunRoute />} />
      <Route path="/brief/:id" element={<RunRoute brief />} />
      <Route path="*" element={<Navigate to="/setup" replace />} />
    </Route>
  </Route></Routes></BrowserRouter>,
)
