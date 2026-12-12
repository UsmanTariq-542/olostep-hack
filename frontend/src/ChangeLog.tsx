import { useEffect, useState } from 'react'
import { api } from './api'
import type { ChangeLog as ChangeLogData } from './types'

const formatDate = new Intl.DateTimeFormat('en-PK', {
  day: 'numeric', month: 'short', year: 'numeric',
  hour: 'numeric', minute: '2-digit', timeZone: 'Asia/Karachi',
})

function formatValue(kind: string, value: string) {
  return kind === 'price' && /^\d+$/.test(value) ? `PKR ${Number(value).toLocaleString('en-PK')}` : value
}

export function ChangeLog({ log }: { log: ChangeLogData }) {
  const [date, setDate] = useState<string>()
  useEffect(() => {
    let active = true
    api.run(log.previous_run_id).then(run => {
      const previous = new Date(run.finished_at || run.started_at)
      if (active && Number.isFinite(previous.valueOf())) setDate(formatDate.format(previous))
    }).catch(() => {
      // The comparison can still be shown with its previous Run ID.
    })
    return () => { active = false }
  }, [log.previous_run_id])

  const previous = date || `Run #${log.previous_run_id}`
  return <section className="change-log" aria-labelledby="change-log-title">
    <h2 id="change-log-title">Change Log</h2>
    {log.changes.length ? <>
      <p>Compared with {previous}.</p>
      <ul className="change-rows">{log.changes.map((change, index) => <li key={index}>
        <strong>{change.restaurant}</strong>
        <p>{change.description}</p>
        {(change.before != null || change.after != null) && <dl>
          {change.before != null && <div><dt>Before</dt><dd>{formatValue(change.kind, change.before)}</dd></div>}
          {change.after != null && <div><dt>After</dt><dd>{formatValue(change.kind, change.after)}</dd></div>}
        </dl>}
      </li>)}</ul>
    </> : <p>No changes since {previous}.</p>}
  </section>
}
