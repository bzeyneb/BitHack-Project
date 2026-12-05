import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  CalendarDays,
  Clock,
  MapPin,
  Users,
  Mic,
  Globe,
  Search,
  Printer,
} from 'lucide-react'

import {
  programApi,
  formatProgramError,
  formatDateTime,
  formatTime,
  toLocalInput,
  SESSION_TYPES,
  SESSION_MODES,
} from '../api/programApi'

import '../programs.css'

export default function PublicProgram() {
  const { slug } = useParams()

  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [day, setDay] = useState('')
  const [type, setType] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    programApi.getPublicProgram(slug, controller.signal)
      .then(result => {
        if (controller.signal.aborted) return

        setData(result)
        setError('')
        setLoading(false)
      })
      .catch(err => {
        if (controller.signal.aborted) return

        setData(null)
        setError(formatProgramError(err))
        setLoading(false)
      })

    return () => controller.abort()
  }, [slug])

  const sessions = data?.sessions || []

  const days = [...new Set(
    sessions.map(item => toLocalInput(item.start_at).slice(0, 10))
  )].sort()

  const filtered = sessions.filter(session => {
    const content = [
      session.title,
      session.theme_name,
      session.room,
      session.chair_name,
      ...(session.communications || []).flatMap(item => [
        item.title,
        item.presenter_name,
      ]),
      ...(session.guests || []).flatMap(item => [
        item.full_name,
        item.talk_title,
      ]),
    ].filter(Boolean).join(' ').toLowerCase()

    return (
      (!search || content.includes(search.trim().toLowerCase())) &&
      (!day || toLocalInput(session.start_at).slice(0, 10) === day) &&
      (!type || session.session_type === type)
    )
  }).sort(
    (a, b) => new Date(a.start_at) - new Date(b.start_at)
  )

  const grouped = filtered.reduce((result, session) => {
    const key = toLocalInput(session.start_at).slice(0, 10)

    if (!result[key]) result[key] = []

    result[key].push(session)

    return result
  }, {})

  if (loading) {
    return (
      <main className="pg-page">
        <div className="pg-empty" role="status">
          Chargement du programme scientifique...
        </div>
      </main>
    )
  }

  if (error || !data) {
    return (
      <main className="pg-page">
        <div className="pg-empty">
          <CalendarDays size={42} />
          <h2>Programme indisponible</h2>
          <p>{error || 'Le programme sera disponible prochainement.'}</p>

          <Link to="/manifestations" className="pg-btn pg-btn-primary">
            Voir les manifestations
          </Link>
        </div>
      </main>
    )
  }

  const event = data.event || {}

  return (
    <main className="pg-page pg-public">

      <header className="pg-hero">
        <div>
          <span className="pg-eyebrow">
            CHINGUETT / PROGRAMME OFFICIEL
          </span>

          <h1>{event.title}</h1>
          <p>Programme scientifique</p>

          <div className="pg-hero-meta">
            <span>
              <CalendarDays size={17} />
              {formatDateTime(event.start_date)}
              {' - '}
              {formatDateTime(event.end_date)}
            </span>

            {event.location && (
              <span>
                <MapPin size={17} />
                {event.location}
              </span>
            )}
          </div>
        </div>

        <Globe size={60} aria-hidden="true" />
      </header>

      <div className="pg-toolbar pg-no-print">
        <Link
          to={`/manifestations/${slug}`}
          className="pg-btn pg-btn-secondary"
        >
          Retour a la manifestation
        </Link>

        <a
          href={`/api/programs/public/${slug}/programme.pdf`}
          className="pg-btn pg-btn-secondary"
        >
          Programme PDF
        </a>

        <a
          href={`/api/programs/public/${slug}/resumes.pdf`}
          className="pg-btn pg-btn-secondary"
        >
          Livre des résumés
        </a>

        <button
          type="button"
          className="pg-btn pg-btn-primary"
          onClick={() => window.print()}
        >
          <Printer size={17} />
          Imprimer le programme
        </button>
      </div>

      <div className="pg-stats">
        <article className="pg-stat">
          <CalendarDays size={24} />
          <span>Sessions scientifiques</span>
          <strong>{sessions.length}</strong>
        </article>

        <article className="pg-stat">
          <Mic size={24} />
          <span>Communications</span>
          <strong>
            {sessions.reduce(
              (total, item) => total + (item.communications || []).length,
              0
            )}
          </strong>
        </article>

        <article className="pg-stat">
          <Users size={24} />
          <span>Intervenants invites</span>
          <strong>
            {sessions.reduce(
              (total, item) => total + (item.guests || []).length,
              0
            )}
          </strong>
        </article>

        <article className="pg-stat">
          <Clock size={24} />
          <span>Jours programmes</span>
          <strong>{days.length}</strong>
        </article>
      </div>

      <section className="pg-panel pg-no-print">
        <div className="pg-panel-heading">
          <div>
            <h2>Explorer le programme</h2>
            <p>Retrouvez les sessions et les intervenants.</p>
          </div>
        </div>

        <div className="pg-filters">
          <label className="pg-search">
            <Search size={18} />

            <input
              aria-label="Rechercher dans le programme"
              placeholder="Session, auteur, sujet..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </label>

          <select
            aria-label="Filtrer par jour"
            value={day}
            onChange={e => setDay(e.target.value)}
          >
            <option value="">Tous les jours</option>

            {days.map(value => (
              <option key={value} value={value}>
                {new Date(`${value}T12:00:00`).toLocaleDateString(
                  'fr-FR',
                  { dateStyle: 'full' }
                )}
              </option>
            ))}
          </select>

          <select
            aria-label="Filtrer par type"
            value={type}
            onChange={e => setType(e.target.value)}
          >
            <option value="">Tous les types</option>

            {Object.entries(SESSION_TYPES).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>

          <button
            type="button"
            className="pg-btn pg-btn-secondary"
            onClick={() => {
              setSearch('')
              setDay('')
              setType('')
            }}
          >
            Reinitialiser
          </button>
        </div>
      </section>

      {filtered.length === 0 && (
        <div className="pg-empty">
          Aucune session ne correspond a votre recherche.
        </div>
      )}

      {Object.entries(grouped).map(([date, items]) => (
        <section className="pg-day-group" key={date}>

          <div className="pg-day-heading">
            <CalendarDays size={22} />

            <h2>
              {new Date(`${date}T12:00:00`).toLocaleDateString(
                'fr-FR',
                { dateStyle: 'full' }
              )}
            </h2>
          </div>

          <div className="pg-timeline">
            {items.map(session => (
              <article
                key={session.id}
                className={`pg-public-session pg-type-${session.session_type.toLowerCase()}`}
              >
                <div className="pg-public-time">
                  <strong>{formatTime(session.start_at)}</strong>
                  <span>{formatTime(session.end_at)}</span>
                </div>

                <div className="pg-public-content">

                  <div className="pg-tags">
                    <span className="pg-tag pg-tag-blue">
                      {SESSION_TYPES[session.session_type]}
                    </span>

                    <span className="pg-tag">
                      {SESSION_MODES[session.mode]}
                    </span>
                  </div>

                  <h3>{session.title}</h3>

                  {session.theme_name && (
                    <p className="pg-theme">{session.theme_name}</p>
                  )}

                  <div className="pg-session-meta">
                    {session.room && (
                      <span>
                        <MapPin size={16} />
                        {session.room}
                      </span>
                    )}

                    {session.chair_name && (
                      <span>
                        <Users size={16} />
                        President : {session.chair_name}
                      </span>
                    )}
                  </div>

                  {session.description && (
                    <p className="pg-description">
                      {session.description}
                    </p>
                  )}

                  {(session.communications || []).length > 0 && (
                    <div className="pg-session-content">
                      <h4>Communications scientifiques</h4>

                      {session.communications.map(item => (
                        <div
                          className="pg-communication-row"
                          key={item.position}
                        >
                          <span className="pg-position">
                            {item.position}
                          </span>

                          <div className="pg-row-content">
                            <strong>{item.title}</strong>

                            <small>
                              Presentateur : {item.presenter_name}
                            </small>

                            {(item.authors || []).map((author, index) => (
                              <small key={index}>
                                {author.full_name}
                                {author.affiliation
                                  ? ` - ${author.affiliation}`
                                  : ''}
                              </small>
                            ))}

                            <small>
                              {item.duration_minutes} min
                              {' - '}
                              {item.presentation_mode === 'REMOTE'
                                ? 'A distance'
                                : 'Presentiel'}
                            </small>
                          </div>
                        </div>
                      ))}
                    </div>
                  )}

                  {(session.guests || []).map(guest => (
                    <div className="pg-public-guest" key={guest.id}>
                      <Mic size={22} />

                      <div>
                        <span className="pg-tag pg-tag-green">
                          Conference invitee
                        </span>

                        <h4>{guest.talk_title}</h4>
                        <strong>{guest.full_name}</strong>
                        <p>{guest.affiliation}</p>

                        {guest.biography && <p>{guest.biography}</p>}

                        <small>
                          {guest.is_remote ? 'A distance' : 'Presentiel'}
                        </small>
                      </div>
                    </div>
                  ))}

                </div>
              </article>
            ))}
          </div>
        </section>
      ))}

      <footer className="pg-public-footer">
        Chinguett - Programme scientifique officiel
        {data.published_at && (
          <p>Publication : {formatDateTime(data.published_at)}</p>
        )}
      </footer>
    </main>
  )
}
