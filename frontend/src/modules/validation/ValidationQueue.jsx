import { useEffect, useState } from 'react'
import '../dashboards/dashboards.css'
import './validation.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'

const titles = {
  n1: 'Validation département / laboratoire (N1)',
  n2: 'Validation faculté (N2)',
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

async function call(path, options = {}) {
  const response = await fetch(`${API}/m1/${path}`, { credentials: 'include', ...options })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(Object.values(body).flat().join(' ') || `Erreur ${response.status}`)
  }
  return body
}

const date = (value) => (value ? new Date(value).toLocaleDateString('fr-FR') : '—')

function Dossier({ level, event, onDone }) {
  const [form, setForm] = useState({})
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const field = (name) => ({
    value: form[name] || '',
    onChange: (e) => setForm({ ...form, [name]: e.target.value }),
  })

  async function decide(decision) {
    setSaving(true)
    setError('')
    try {
      const body = { decision, comment: form.comment || '' }
      if (level === 'n2') body.allocated_resources = form.resources || ''
      if (event.needs_budget_code && decision === 'APPROVED') {
        body.allocated_budget = form.budget || undefined
        body.budget_code = form.code || ''
      }
      const result = await call(`${level}/events/${event.id}/decision/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify(body),
      })
      onDone(result.message)
    } catch (err) {
      setError(err.message)
      setSaving(false)
    }
  }

  return (
    <article className="tb-panel validation-card">
      <div className="validation-head">
        <h3>{event.title}</h3>
        <span className="tb-badge tb-badge-wait">{event.status_label}</span>
      </div>
      <p className="validation-meta">{event.event_type_label} · {event.institution_name} · {event.organizer_name}</p>
      <p>Du {date(event.start_date)} au {date(event.end_date)} · {event.location}</p>
      <p>Budget prévisionnel : {Number(event.estimated_budget).toLocaleString('fr-FR')} DA</p>
      <p>Circuit : {event.circuit.join(' → ')}</p>
      <p>{event.objectives}</p>
      {event.documents?.length > 0 && (
        <p>
          Documents joints :{' '}
          {event.documents.map((d) => <a key={d.id} href={d.url} style={{ marginRight: 12 }}>{d.name}</a>)}
        </p>
      )}
      {event.warnings.map((text) => <p key={text} className="validation-warning">⚠ {text}</p>)}
      {event.validations.length > 0 && (
        <ul>
          {event.validations.map((v) => (
            <li key={v.id}>
              <span>{v.level} · {v.decision === 'APPROVED' ? 'Accepté' : 'Refusé'} · {new Date(v.created_at).toLocaleString('fr-FR')}</span>
              <span>{v.comment}</span>
            </li>
          ))}
        </ul>
      )}

      <label>Avis motivé (motif obligatoire en cas de refus)
        <textarea rows={3} {...field('comment')} />
      </label>
      {level === 'n2' && (
        <label>Ressources allouées (ou « Aucune »)
          <input {...field('resources')} />
        </label>
      )}
      {event.needs_budget_code && (
        <div className="validation-row">
          <label>Budget accordé (DA)
            <input type="number" min="0" {...field('budget')} />
          </label>
          <label>Code budgétaire
            <input {...field('code')} />
          </label>
        </div>
      )}
      {error && <p role="alert" className="validation-error">{error}</p>}
      <div className="tb-tabs">
        <button type="button" className="tb-btn-primary" disabled={saving} onClick={() => decide('APPROVED')}>
          {event.needs_budget_code ? 'Valider et publier' : 'Valider et transmettre'}
        </button>
        <button type="button" className="tb-btn-danger" disabled={saving} onClick={() => decide('REJECTED')}>Refuser</button>
      </div>
    </article>
  )
}

export default function ValidationQueue({ level }) {
  const [events, setEvents] = useState(null)
  const [message, setMessage] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true
    call(`${level}/events/`)
      .then((data) => active && setEvents(Array.isArray(data) ? data : data.results))
      .catch((err) => active && setMessage(err.message))
    return () => {
      active = false
    }
  }, [level, version])

  return (
    <section className="tb-page">
      <h1>{titles[level]}</h1>
      {message && <p role="status" className="tb-message">{message}</p>}
      {events === null && !message && <p>Chargement…</p>}
      {events?.length === 0 && <p>Aucun dossier en attente.</p>}
      {events?.map((event) => (
        <Dossier
          key={event.id}
          level={level}
          event={event}
          onDone={(text) => {
            setMessage(text)
            setVersion((value) => value + 1)
          }}
        />
      ))}
    </section>
  )
}
