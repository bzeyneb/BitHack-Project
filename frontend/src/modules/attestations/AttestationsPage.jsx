import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext'
import '../dashboards/dashboards.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'

async function request(path, options = {}) {
  const response = await fetch(`${API}/${path}`, { credentials: 'include', ...options })
  const body = await response.json()
  if (!response.ok) {
    const detail = Array.isArray(body) ? body[0] : body.detail
    throw new Error(detail || `Erreur ${response.status}`)
  }
  return body
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

export default function AttestationsPage() {
  const { hasRole } = useAuth()
  const organizer = hasRole('A2', 'N1', 'N4')
  const [items, setItems] = useState(null)
  const [events, setEvents] = useState([])
  const [message, setMessage] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true

    request('attestations/mine/')
      .then((data) => active && setItems(data.results))
      .catch((err) => active && setMessage(err.message))

    if (organizer) {
      request('programs/events/')
        .then((data) => active && setEvents(data))
        .catch((err) => active && setMessage(err.message))
    }

    return () => {
      active = false
    }
  }, [organizer, version])

  async function issue(id) {
    setMessage('')
    try {
      const { created } = await request(`attestations/events/${id}/issue/`, {
        method: 'POST',
        headers: { 'X-CSRFToken': csrfToken() },
      })
      setMessage(
        `Nouvelles attestations : ${created.participation} participation, ` +
        `${created.communication} communication, ${created.evaluator} évaluateur, ` +
        `${created.organisation} comité d’organisation, ${created.volunteer} bénévole.`,
      )
      setVersion((value) => value + 1)
    } catch (err) {
      setMessage(err.message)
    }
  }

  return (
    <section className="tb-page">
      <h1>Attestations</h1>
      {message && <p role="status" className="tb-message">{message}</p>}

      {events.length > 0 && (
        <article className="tb-panel">
          <h3>Délivrer (après la fin de l'événement)</h3>
          {events.map((event) => (
            <p key={event.id}>
              {event.title}{' '}
              <button type="button" onClick={() => issue(event.id)}>Délivrer les attestations</button>
            </p>
          ))}
        </article>
      )}

      <article className="tb-panel">
        <h3>Mes attestations</h3>
        {items === null && <p>Chargement…</p>}
        {items?.length === 0 && <p>Aucune attestation disponible.</p>}
        <ul>
          {items?.map((item) => (
            <li key={item.code}>
              <span>{item.kind} — {item.event}</span>
              <span className="tb-links">
                <a className="tb-btn" href={`${API}/${item.pdf}`}>PDF</a>
                <Link className="tb-btn" to={`/verification/${item.code}`}>Vérifier</Link>
              </span>
            </li>
          ))}
        </ul>
      </article>
    </section>
  )
}
