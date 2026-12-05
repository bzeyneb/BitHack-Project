import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import '../dashboards/dashboards.css'
import '../validation/validation.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'
const date = (value) => (value ? new Date(value).toLocaleDateString('fr-FR') : '—')

export default function AgendaPage() {
  const [filters, setFilters] = useState({ faculty: '', type: '', from: '', to: '' })
  const [data, setData] = useState(null)
  const [types, setTypes] = useState([])
  const [error, setError] = useState('')

  useEffect(() => {
    fetch(`${API}/m1/event-types/`)
      .then((r) => (r.ok ? r.json() : []))
      .then(setTypes)
      .catch(() => {})
  }, [])

  useEffect(() => {
    let active = true
    const query = new URLSearchParams(Object.entries(filters).filter(([, v]) => v))
    fetch(`${API}/m1/agenda/?${query}`, { credentials: 'include' })
      .then((r) => {
        if (!r.ok) throw new Error('Agenda indisponible')
        return r.json()
      })
      .then((body) => active && setData(body))
      .catch((err) => active && setError(err.message))
    return () => {
      active = false
    }
  }, [filters])

  const bind = (name) => ({
    value: filters[name],
    onChange: (e) => setFilters({ ...filters, [name]: e.target.value }),
  })

  return (
    <section className="tb-page">
      <h1>Agenda des manifestations</h1>
      <p className="tb-lead">{data?.internal ? 'Vue interne : publiées et en cours de validation.' : 'Manifestations publiées.'}</p>
      <div className="tb-panel tb-filters">
        <label>Faculté
          <select {...bind('faculty')}>
            <option value="">Toutes</option>
            {data?.faculties.map((f) => <option key={f.id} value={f.id}>{f.name}</option>)}
          </select>
        </label>
        <label>Type
          <select {...bind('type')}>
            <option value="">Tous</option>
            {types.map((t) => <option key={t.code} value={t.code}>{t.label}</option>)}
          </select>
        </label>
        <label>Du <input type="date" {...bind('from')} /></label>
        <label>Au <input type="date" {...bind('to')} /></label>
      </div>
      {error && <p role="alert">{error}</p>}
      {data?.events.length === 0 && <p>Aucune manifestation.</p>}
      {data?.events.map((event) => (
        <article key={event.id} className="tb-panel">
          <div className="validation-head">
            <h3>{event.title}</h3>
            <span className={`tb-badge ${event.published ? 'tb-badge-ok' : 'tb-badge-wait'}`}>{event.status}</span>
          </div>
          <p>{date(event.start_date)} — {date(event.end_date)} · {event.type}</p>
          <p className="validation-meta">{event.faculty || event.entity}</p>
          {event.published && (
            <p><Link className="tb-btn" to={`/manifestations/${event.slug}`}>Voir la page publique</Link></p>
          )}
          {event.warnings.map((text) => <p key={text} className="validation-warning">⚠ {text}</p>)}
        </article>
      ))}
    </section>
  )
}
