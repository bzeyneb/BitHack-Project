
import { useEffect, useState } from 'react'
import { publicApi } from '../../api/m3Api'
import '../../styles/m3.css'
import '../../styles/call-for-papers.css'
import SubmissionWizard from './SubmissionWizard'
import AuthorDashboard from './AuthorDashboard'

const STATUS = {
  OPEN: {
    label: 'Soumissions ouvertes',
    color: 'success',
  },
  CLOSED: {
    label: 'Soumissions clôturées',
    color: 'danger',
  },
  UPCOMING: {
    label: 'Prochainement',
    color: 'warning',
  },
  NOT_CONFIGURED: {
    label: 'Dates non configurées',
    color: 'neutral',
  },
}

function formatDate(value) {
  if (!value) return 'Non configurée'

  return new Date(value).toLocaleDateString('fr-FR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

export default function CallForPapers() {
  const [calls, setCalls] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [selectedEvent, setSelectedEvent] = useState(null)
  const [submissionEvent, setSubmissionEvent] = useState(null)
  const [showAuthorDashboard, setShowAuthorDashboard] = useState(false)
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    publicApi.listCalls(controller.signal)
      .then(data => {
        setCalls(
          Array.isArray(data) ? data : data.results ?? []
        )
        setLoading(false)
      })
      .catch(err => {
        if (err.name !== 'AbortError') {
          setError(err.message)
          setLoading(false)
        }
      })

    return () => controller.abort()
  }, [retry])

  const openCount = calls.filter(
    event => event.is_submission_open
  ).length

  const themeCount = calls.reduce(
    (total, event) => total + (event.themes?.length || 0),
    0
  )

  const filteredCalls = calls.filter(event => {
    const searchableText = [
      event.title,
      event.institution_name,
      event.location,
      event.description,
      ...(event.themes || []).map(theme => theme.name),
    ].join(' ').toLowerCase()

    const matchesSearch = searchableText.includes(
      search.trim().toLowerCase()
    )

    const matchesFilter =
      filter === 'ALL' || event.call_status === filter


    return matchesSearch && matchesFilter
  })

  // SUBMISSION WIZARD
  if (submissionEvent) {
    return (
      <SubmissionWizard
        key={submissionEvent.id}
        event={submissionEvent}
        onClose={() => setSubmissionEvent(null)}
      />
    )
  }
  if (showAuthorDashboard) {
  return (
    <AuthorDashboard
      onBack={() => setShowAuthorDashboard(false)}
    />
  )
}

  return (
    <div className="m3-app m3-cfp">


      {/* HEADER */}
      <header className="m3-cfp-header">
        <div className="m3-container m3-cfp-nav">
          <div className="m3-cfp-brand">
            <div className="m3-cfp-logo">U</div>

            <div>
              <h2>UniScience</h2>
              <span>Plateforme scientifique universitaire</span>
            </div>
          </div>

          <button type="button"
          className="m3-btn m3-btn-primary"
          onClick={() => setShowAuthorDashboard(true)}
        >
         Mon espace chercheur →
        </button>
        </div>
      </header>

      {/* HERO */}
      <section className="m3-cfp-hero">
        <div className="m3-container">
          <span className="m3-cfp-eyebrow">
            RECHERCHE · INNOVATION · COLLABORATION
          </span>

          <h1>
            Votre recherche mérite
            <br />
            <span>d'être partagée.</span>
          </h1>

          <p>
            Découvrez les manifestations scientifiques,
            explorez les thématiques de recherche et
            soumettez vos travaux en toute confiance.
          </p>

          <div className="m3-cfp-search">
            <span aria-hidden="true">⌕</span>

            <input
              type="search"
              aria-label="Rechercher un événement scientifique"
              placeholder="Rechercher une conférence, un thème..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>
        </div>
      </section>

      <main className="m3-container m3-cfp-main">

        {/* STATISTICS */}
        <section className="m3-cfp-stats"
          aria-label="Statistiques scientifiques">

          <div className="m3-card m3-cfp-stat">
            <span className="m3-cfp-stat-icon">01</span>
            <strong>{loading ? '—' : calls.length}</strong>
            <span>Événements scientifiques</span>
          </div>

          <div className="m3-card m3-cfp-stat">
            <span className="m3-cfp-stat-icon green">02</span>
            <strong>{loading ? '—' : openCount}</strong>
            <span>Appels ouverts</span>
          </div>

          <div className="m3-card m3-cfp-stat">
            <span className="m3-cfp-stat-icon purple">03</span>
            <strong>{loading ? '—' : themeCount}</strong>
            <span>Thématiques scientifiques</span>
          </div>
        </section>

        {/* FILTERS */}
        <section className="m3-cfp-toolbar">
          <div>
            <h2>Appels à communications</h2>
            <p className="m3-muted">
              {filteredCalls.length} événement(s) disponible(s)
            </p>
          </div>

          <select
            className="m3-input"
            aria-label="Filtrer les événements"
            value={filter}
            onChange={e => setFilter(e.target.value)}
          >
            <option value="ALL">Tous les événements</option>
            <option value="OPEN">Soumissions ouvertes</option>
            <option value="UPCOMING">Prochainement</option>
            <option value="CLOSED">Clôturés</option>
          </select>
        </section>

        {/* LOADING */}
        {loading && (
          <div className="m3-empty" role="status">
            <div className="m3-spinner" />
            Chargement des événements...
          </div>
        )}

        {/* ERROR */}
        {error && (
          <div className="m3-error" role="alert">
            <p>{error}</p>

            <button
              className="m3-btn m3-btn-outline"
              onClick={() => {
                setError(null)
                setLoading(true)
                setRetry(value => value + 1)
              }}
            >
              Réessayer
            </button>
          </div>
        )}

        {/* EMPTY STATE */}
        {!loading && !error && filteredCalls.length === 0 && (
          <div className="m3-card m3-empty">
            <h3>Aucun événement trouvé</h3>
            <p>Essayez une autre recherche.</p>

            <button
              className="m3-btn m3-btn-outline"
              onClick={() => {
                setSearch('')
                setFilter('ALL')
              }}
            >
              Réinitialiser les filtres
            </button>
          </div>
        )}

        {/* EVENT CARDS */}
        {!loading && !error && (
          <section className="m3-cfp-grid">

            {filteredCalls.map(event => {
              const status = STATUS[event.call_status] || {
                label: 'Indisponible',
                color: 'neutral',
              }

              return (
                <article
                  className="m3-cfp-event"
                  key={event.id}
                >
                  <div className="m3-cfp-banner">
                    <div className="m3-cfp-orbit orbit-one" />
                    <div className="m3-cfp-orbit orbit-two" />
                    <div className="m3-cfp-orbit orbit-three" />

                    <span>
                      SCIENTIFIC EVENT
                    </span>

                    <strong>
                      {event.event_type_label || 'Conférence'}
                    </strong>
                  </div>

                  <div className="m3-cfp-event-body">

                    <span className={
                      `m3-badge m3-badge-${status.color}`
                    }>
                      {status.label}
                    </span>

                    <h3>{event.title}</h3>

                    <p className="m3-muted">
                      {event.institution_name}
                    </p>

                    <div className="m3-cfp-meta">
                      <p>
                        <strong>Lieu :</strong>{' '}
                        {event.location || 'À préciser'}
                      </p>

                      <p>
                        <strong>Date limite :</strong>{' '}
                        {formatDate(event.submission_deadline)}
                      </p>
                    </div>

                    <div className="m3-cfp-themes">
                      {(event.themes || []).map(theme => (
                        <span key={theme.id}>
                          {theme.name}
                        </span>
                      ))}
                    </div>

                    <div className="m3-cfp-security">
                      Évaluation scientifique en double aveugle
                    </div>

                    <button
                      className="m3-btn m3-btn-primary"
                      onClick={() => setSelectedEvent(event)}
                    >
                      Voir les détails →
                    </button>

                  </div>
                </article>
              )
            })}
          </section>
        )}

        {/* EVENT DETAILS */}
        {selectedEvent && (
          <section className="m3-card m3-cfp-details">
            <div className="m3-cfp-toolbar">
              <h2>{selectedEvent.title}</h2>

              <button
                className="m3-btn m3-btn-outline"
                onClick={() => setSelectedEvent(null)}
              >
                Fermer
              </button>
            </div>

            <p>
              {selectedEvent.description ||
                'Manifestation scientifique universitaire.'}
            </p>

            <h3>Calendrier scientifique</h3>

            <div className="m3-cfp-dates">
              {[
                ['Ouverture', selectedEvent.submission_start],
                ['Date limite', selectedEvent.submission_deadline],
                ['Fin des évaluations', selectedEvent.review_deadline],
                ['Notification', selectedEvent.notification_date],
              ].map(([label, date]) => (
                <div key={label}>
                  <span>{label}</span>
                  <strong>{formatDate(date)}</strong>
                </div>
              ))}
            </div>

            <h3>Instructions de soumission</h3>

            <p>
              {selectedEvent.submission_instructions ||
                'Consultez les instructions de l’organisateur.'}
            </p>

            <div className="m3-cfp-themes">
              {(selectedEvent.themes || []).map(theme => (
                <span key={theme.id}>{theme.name}</span>
              ))}
            </div>


            <p className="m3-cfp-security">
              {selectedEvent.is_submission_open
                ? 'Les soumissions sont actuellement ouvertes.'
                : 'Les soumissions ne sont pas disponibles actuellement.'}
            </p>

            {/* SUBMISSION BUTTON */}
            <div className="m3-cfp-submit-actions">
              <button
                type="button"
                className="m3-btn m3-btn-primary"
                disabled={!selectedEvent.is_submission_open}
                onClick={() => setSubmissionEvent(selectedEvent)}
              >
                {selectedEvent.is_submission_open
                  ? 'Soumettre une communication →'
                  : 'Soumissions indisponibles'}
              </button>

              <p className="m3-muted">
                {selectedEvent.is_submission_open
                  ? 'Déposez votre article en quatre étapes sécurisées.'
                  : 'La période de soumission n’est pas ouverte.'}
              </p>
            </div>

          </section>
        )}



      </main>

      <footer className="m3-cfp-footer">
        UniScience · Manifestations scientifiques · BitHack 2.0
      </footer>

    </div>
  )
}
