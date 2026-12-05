import { useEffect, useState } from 'react'
import '../dashboards/dashboards.css'
import '../validation/validation.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'
const roles = [
  ['PRESIDENT', 'Président'], ['TREASURER', 'Trésorier'], ['LOGISTICS', 'Logistique'],
  ['COMMUNICATION', 'Communication'], ['VOLUNTEER', 'Bénévole'],
]

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

async function call(path, options = {}) {
  const response = await fetch(`${API}/m1/${path}`, { credentials: 'include', ...options })
  if (response.status === 204) return null
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(Object.values(body).flat().join(' ') || `Erreur ${response.status}`)
  return body
}

function Committee({ eventId }) {
  const [data, setData] = useState(null)
  const [payments, setPayments] = useState(null)
  const [form, setForm] = useState({ username: '', role: 'VOLUNTEER' })
  const [message, setMessage] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true
    call(`events/${eventId}/organisation/`)
      .then((d) => active && setData(d))
      .catch((err) => active && setMessage(err.message))
    call(`events/${eventId}/payments/`)
      .then((d) => active && setPayments(d))
      .catch(() => active && setPayments(null))
    return () => {
      active = false
    }
  }, [eventId, version])

  async function send(path, options) {
    setMessage('')
    try {
      await call(path, { ...options, headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() } })
      setVersion((v) => v + 1)
    } catch (err) {
      setMessage(err.message)
    }
  }

  return (
    <>
      {message && <p role="status" className="tb-message">{message}</p>}
      <article className="tb-panel">
        <h3>Membres</h3>
        {data?.members.length === 0 && <p>Aucun membre.</p>}
        <ul>
          {data?.members.map((m) => (
            <li key={m.id}>
              <span>{m.name} <span className="tb-badge">{m.role_label}</span></span>
              {data.can_manage && (
                <button type="button" onClick={() => send(`events/${eventId}/organisation/${m.id}/`, { method: 'DELETE' })}>Retirer</button>
              )}
            </li>
          ))}
        </ul>
      </article>
      {data?.can_manage && (
        <form
          className="tb-panel validation-card"
          onSubmit={(e) => {
            e.preventDefault()
            send(`events/${eventId}/organisation/`, { method: 'POST', body: JSON.stringify(form) })
          }}
        >
          <h3>Ajouter un membre</h3>
          <div className="validation-row">
            <label>Identifiant ou e-mail
              <input required value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} />
            </label>
            <label>Rôle
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                {roles.map(([k, label]) => <option key={k} value={k}>{label}</option>)}
              </select>
            </label>
          </div>
          <p><button type="submit">Ajouter</button></p>
        </form>
      )}
      {payments && (
        <article className="tb-panel">
          <h3>Paiements</h3>
          <div className="tb-scroll">
            <table>
              <thead><tr><th>Nom</th><th>Montant</th><th>Statut</th></tr></thead>
              <tbody>
                {payments.map((p, i) => <tr key={i}><td>{p.full_name}</td><td>{p.amount} DA</td><td>{p.payment_status}</td></tr>)}
              </tbody>
            </table>
          </div>
        </article>
      )}
    </>
  )
}

export default function OrganisationPage() {
  const [events, setEvents] = useState(null)
  const [selected, setSelected] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    call('organisation/events/').then(setEvents).catch((err) => setError(err.message))
  }, [])

  const eventId = selected || events?.[0]?.id

  return (
    <section className="tb-page">
      <h1>Comité d’organisation</h1>
      {error && <p role="alert">{error}</p>}
      {events?.length === 0 && <p>Vous ne participez à l’organisation d’aucune manifestation.</p>}
      {eventId && (
        <>
          <div className="tb-panel tb-filters">
            <label>Manifestation
              <select value={eventId} onChange={(e) => setSelected(e.target.value)}>
                {events.map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
              </select>
            </label>
          </div>
          <Committee key={eventId} eventId={eventId} />
        </>
      )}
    </section>
  )
}
