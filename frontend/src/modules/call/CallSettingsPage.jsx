import { useEffect, useState } from 'react'
import '../dashboards/dashboards.css'
import '../validation/validation.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'
const dates = [
  ['submission_start', 'Ouverture des soumissions'],
  ['submission_deadline', 'Date limite de soumission'],
  ['review_deadline', 'Fin des évaluations'],
  ['notification_date', 'Notification des décisions'],
]

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

async function call(path, options = {}) {
  const response = await fetch(`${API}/m1/${path}`, { credentials: 'include', ...options })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(Object.values(body).flat().map((v) => (typeof v === 'string' ? v : JSON.stringify(v))).join(' ') || `Erreur ${response.status}`)
  }
  return body
}

const toLocal = (value) => {
  if (!value) return ''
  const d = new Date(value)
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

function Form({ eventId }) {
  const [form, setForm] = useState(null)
  const [message, setMessage] = useState('')

  useEffect(() => {
    let active = true
    call(`events/${eventId}/call/`)
      .then((d) => active && setForm({
        ...Object.fromEntries(dates.map(([k]) => [k, toLocal(d[k])])),
        submission_instructions: d.submission_instructions,
        themes: d.themes.join('\n'),
        criteria: d.review_criteria.map((c) => `${c.name} : ${c.weight}`).join('\n'),
        reason: '',
      }))
      .catch((err) => active && setMessage(err.message))
    return () => {
      active = false
    }
  }, [eventId])

  if (!form) return <p role="status">{message || 'Chargement…'}</p>

  const bind = (name) => ({
    value: form[name],
    required: name !== 'submission_instructions',
    onChange: (e) => setForm({ ...form, [name]: e.target.value }),
  })
  const lines = (text) => text.split('\n').map((l) => l.trim()).filter(Boolean)

  async function save(event) {
    event.preventDefault()
    setMessage('')
    try {
      await call(`events/${eventId}/call/`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify({
          ...Object.fromEntries(dates.map(([k]) => [k, new Date(form[k]).toISOString()])),
          submission_instructions: form.submission_instructions,
          themes: lines(form.themes),
          review_criteria: lines(form.criteria).map((line) => {
            const [name, weight] = line.split(':')
            return { name: name.trim(), weight: Number(weight) }
          }),
          reason: form.reason,
        }),
      })
      setMessage('Appel à communications enregistré.')
    } catch (err) {
      setMessage(err.message)
    }
  }

  return (
    <form className="tb-panel validation-card" onSubmit={save}>
      <div className="validation-row">
        {dates.map(([name, label]) => (
          <label key={name}>{label}<input type="datetime-local" {...bind(name)} /></label>
        ))}
      </div>
      <label>Consignes aux auteurs<textarea rows={3} {...bind('submission_instructions')} /></label>
      <label>Thèmes (un par ligne)<textarea rows={4} {...bind('themes')} /></label>
      <label>Critères pondérés (un par ligne, « Nom : poids »)<textarea rows={4} {...bind('criteria')} /></label>
      <label>Motif de la modification<input {...bind('reason')} /></label>
      {message && <p role="status" className="tb-message">{message}</p>}
      <p><button type="submit" className="tb-btn-primary">Enregistrer</button></p>
    </form>
  )
}

export default function CallSettingsPage() {
  const [events, setEvents] = useState([])
  const [selected, setSelected] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    call('events/')
      .then((d) => setEvents(Array.isArray(d) ? d : d.results))
      .catch((err) => setError(err.message))
  }, [])

  const eventId = selected || events[0]?.id

  return (
    <section className="tb-page">
      <h1>Appel à communications</h1>
      {error && <p role="alert">{error}</p>}
      <div className="tb-panel tb-filters">
        <label>Manifestation
          <select value={eventId || ''} onChange={(e) => setSelected(e.target.value)}>
            {events.map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
          </select>
        </label>
      </div>
      {eventId && <Form key={eventId} eventId={eventId} />}
      {eventId && <Tariffs key={`t-${eventId}`} eventId={eventId} />}
      {eventId && <Waitlist key={`w-${eventId}`} eventId={eventId} />}
      {eventId && <Needs key={`n-${eventId}`} eventId={eventId} />}
      {eventId && <Lifecycle key={`l-${eventId}`} eventId={eventId} />}
    </section>
  )
}

function Tariff({ eventId, item, onSaved }) {
  const [price, setPrice] = useState(item.price)
  const [online, setOnline] = useState(item.online_price ?? '')
  const [reason, setReason] = useState('')
  const [message, setMessage] = useState('')

  async function save(event) {
    event.preventDefault()
    try {
      await call(`events/${eventId}/tariffs/`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify({ category: item.id, price, online_price: online === '' ? null : online, reason }),
      })
      setReason('')
      setMessage('Tarif enregistré et journalisé.')
      onSaved?.()
    } catch (err) {
      setMessage(err.message)
    }
  }

  return (
    <form className="validation-row" onSubmit={save}>
      <label>{item.label} : présentiel (DA)<input type="number" min="0" required value={price} onChange={(e) => setPrice(e.target.value)} /></label>
      <label>En ligne (DA)<input type="number" min="0" value={online} onChange={(e) => setOnline(e.target.value)} /></label>
      <label>Motif<input required value={reason} onChange={(e) => setReason(e.target.value)} /></label>
      <p><button type="submit">Modifier</button> {message}</p>
    </form>
  )
}

function Tariffs({ eventId }) {
  const [items, setItems] = useState([])

  useEffect(() => {
    let active = true
    call(`events/${eventId}/tariffs/`)
      .then((d) => active && setItems(d))
      .catch(() => {})
    return () => {
      active = false
    }
  }, [eventId])

  if (items.length === 0) return null

  return (
    <article className="tb-panel validation-card">
      <h3>Tarifs d'inscription</h3>
      {items.map((item) => <Tariff key={item.id} eventId={eventId} item={item} />)}
    </article>
  )
}

function Waitlist({ eventId }) {
  const [data, setData] = useState(null)
  const [capacity, setCapacity] = useState('')
  const [reason, setReason] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    let active = true
    call(`events/${eventId}/waitlist/`)
      .then((d) => {
        if (!active) return
        setData(d)
        setCapacity(d.onsite_capacity ?? '')
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [eventId])

  if (!data) return null

  async function save(event) {
    event.preventDefault()
    try {
      const d = await call(`events/${eventId}/waitlist/`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify({ onsite_capacity: Number(capacity), reason }),
      })
      setData(d)
      setReason('')
      setMessage(`Capacité enregistrée. Places attribuées depuis la liste : ${d.promoted}.`)
    } catch (err) {
      setMessage(err.message)
    }
  }

  return (
    <article className="tb-panel validation-card">
      <h3>Capacité et liste d'attente</h3>
      <p>Places en présentiel restantes : {data.onsite_remaining ?? 'sans limite'}</p>
      <form className="validation-row" onSubmit={save}>
        <label>Capacité en présentiel<input type="number" min="0" required value={capacity} onChange={(e) => setCapacity(e.target.value)} /></label>
        <label>Motif<input required value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <p><button type="submit">Enregistrer</button></p>
      </form>
      {message && <p role="status" className="tb-message">{message}</p>}
      {data.entries.length === 0
        ? <p>Personne sur la liste d'attente.</p>
        : (
          <ol>
            {data.entries.map((e, i) => <li key={i}>{e.full_name} ({e.category}) : {e.status}</li>)}
          </ol>
        )}
    </article>
  )
}

function Needs({ eventId }) {
  const [data, setData] = useState(null)

  useEffect(() => {
    let active = true
    call(`events/${eventId}/needs/`)
      .then((d) => active && setData(d))
      .catch(() => {})
    return () => {
      active = false
    }
  }, [eventId])

  if (!data) return null

  return (
    <article className="tb-panel validation-card">
      <h3>Repas et besoins des participants</h3>
      <p>Repas à prévoir : {data.meals_confirmed} confirmés, {data.meals_pending} en attente de paiement.</p>
      <ul>
        {data.diets.map((d) => <li key={d.label}>{d.label} : {d.count}</li>)}
      </ul>
      {data.special_needs.length === 0
        ? <p>Aucun besoin particulier signalé.</p>
        : (
          <ul>
            {data.special_needs.map((n, i) => <li key={i}>{n.full_name} : {n.need}</li>)}
          </ul>
        )}
    </article>
  )
}

function Lifecycle({ eventId }) {
  const [reason, setReason] = useState('')
  const [newStart, setNewStart] = useState('')
  const [editionStart, setEditionStart] = useState('')
  const [editionEnd, setEditionEnd] = useState('')
  const [message, setMessage] = useState('')

  async function post(path, body, success) {
    setMessage('')
    try {
      const d = await call(`events/${eventId}/${path}/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
        body: JSON.stringify(body),
      })
      setMessage(success(d))
    } catch (err) {
      setMessage(err.message)
    }
  }

  function postpone(event) {
    event.preventDefault()
    post('change', { action: 'POSTPONE', reason, start_date: new Date(newStart).toISOString() },
      () => 'Manifestation reportée. Les participants sont prévenus.')
  }

  function cancel() {
    if (!reason.trim()) {
      setMessage('Indiquez le motif.')
      return
    }
    if (!window.confirm('Annuler définitivement cette manifestation et prévenir les participants ?')) return
    post('change', { action: 'CANCEL', reason },
      () => 'Manifestation annulée. Les participants sont prévenus.')
  }

  function edition(event) {
    event.preventDefault()
    post('new-edition', {
      start_date: new Date(editionStart).toISOString(),
      end_date: new Date(editionEnd).toISOString(),
    }, (d) => `Brouillon créé : ${d.title}. Complétez-le puis soumettez-le à validation.`)
  }

  return (
    <article className="tb-panel validation-card">
      <h3>Report, annulation et nouvelle édition</h3>
      <form className="validation-row" onSubmit={postpone}>
        <label>Motif<input required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} /></label>
        <label>Nouvelle date de début<input type="datetime-local" required value={newStart} onChange={(e) => setNewStart(e.target.value)} /></label>
        <p>
          <button type="submit">Reporter</button>{' '}
          <button type="button" onClick={cancel}>Annuler la manifestation</button>
        </p>
      </form>
      <form className="validation-row" onSubmit={edition}>
        <label>Édition suivante : début<input type="datetime-local" required value={editionStart} onChange={(e) => setEditionStart(e.target.value)} /></label>
        <label>Fin<input type="datetime-local" required value={editionEnd} onChange={(e) => setEditionEnd(e.target.value)} /></label>
        <p><button type="submit">Créer le brouillon</button></p>
      </form>
      {message && <p role="status" className="tb-message">{message}</p>}
    </article>
  )
}
