
import { useEffect, useState } from 'react'
import { presidentApi } from '../../api/m3Api'
import SubmissionReviewDetail from './SubmissionReviewDetail'
import '../../styles/m3.css'
import '../../styles/president-dashboard.css'

const STATUS = {
  SUBMITTED: {
    label: 'Soumise',
    color: 'warning',
  },
  UNDER_REVIEW: {
    label: 'En évaluation',
    color: 'purple',
  },
  REVIEWED: {
    label: 'Évaluée',
    color: 'blue',
  },
  DECIDED: {
    label: 'Décision rendue',
    color: 'success',
  },
}

const DECISIONS = {
  ACCEPTED: {
    label: 'Acceptée',
    color: 'success',
  },
  REJECTED: {
    label: 'Refusée',
    color: 'danger',
  },
  MINOR_REVISION: {
    label: 'Révision mineure',
    color: 'warning',
  },
}

function formatDate(value) {
  if (!value) return '—'
  return new Date(value).toLocaleString('fr-FR')
}

function formatScore(value) {
  if (value == null) return '—'
  return Number(value).toFixed(2)
}

function ProgressBar({ value }) {
  const percentage = Math.max(
    0,
    Math.min(100, Number(value) || 0)
  )

  return (
    <div
      className="m3-president-progress-track"
      role="progressbar"
      aria-valuenow={percentage}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label="Progression des évaluations"
    >
      <div style={{ width: `${percentage}%` }} />
    </div>
  )
}

function StatCard({ label, value, color, number }) {
  return (
    <article className="m3-card m3-president-stat">
      <span className={`m3-president-stat-icon ${color}`}>
        {number}
      </span>

      <strong>{value}</strong>

      <span>{label}</span>
    </article>
  )
}

function SubmissionCard({ submission, onSelect }) {
  const status = STATUS[submission.status] || {
    label: submission.status,
    color: 'neutral',
  }

  const decision = DECISIONS[submission.decision]

  return (
    <article className="m3-card m3-president-submission">
      <div className="m3-president-submission-header">
        <div>
          <span className="m3-president-theme">
            {submission.theme_name}
          </span>

          <h3>{submission.title}</h3>

          <p className="m3-muted">
            Communication #{submission.id}
          </p>
        </div>

        <div className="m3-president-badges">
          <span
            className={`m3-president-badge ${status.color}`}
          >
            {status.label}
          </span>

          {decision && (
            <span
              className={`m3-president-badge ${decision.color}`}
            >
              {decision.label}
            </span>
          )}
        </div>
      </div>

      <div className="m3-president-submission-meta">
        <div>
          <small>Évaluations terminées</small>

          <strong>
            {submission.completed_reviews}
            {' / '}
            {submission.required_reviews}
          </strong>
        </div>

        <div>
          <small>Score moyen</small>

          <strong>
            {formatScore(submission.average_score)}
            {' / 100'}
          </strong>
        </div>

        <div>
          <small>Date de soumission</small>

          <strong>
            {formatDate(submission.submitted_at)}
          </strong>
        </div>
      </div>

      <div className="m3-president-progress-label">
        <span>Progression des évaluations</span>

        <strong>
          {Number(submission.progress || 0).toFixed(0)}%
        </strong>
      </div>

      <ProgressBar value={submission.progress} />

      {submission.ready_for_decision && (
        <div className="m3-president-ready">
          ✓ Toutes les évaluations sont terminées.
          Cette communication est prête pour décision.
        </div>
      )}

      <div className="m3-president-card-actions">
        <button
          type="button"
          className="m3-btn m3-btn-primary"
          disabled={typeof onSelect !== 'function'}
          onClick={() => onSelect?.(submission)}
        >
          {submission.ready_for_decision
            ? 'Prendre une décision →'
            : 'Consulter le dossier →'}
        </button>
      </div>
    </article>
  )
}

export default function PresidentDashboard({
  onBack,
}) {
  const [allSubmissions, setAllSubmissions] = useState([])
  const [eventId, setEventId] = useState('')
  const [dashboard, setDashboard] = useState(null)

  const [loading, setLoading] = useState(true)
  const [dashboardLoading, setDashboardLoading] = useState(false)

  const [error, setError] = useState('')
  const [dashboardError, setDashboardError] = useState('')

  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [retry, setRetry] = useState(0)
  const [selectedSubmission, setSelectedSubmission] = useState(null)

  useEffect(() => {
    const controller = new AbortController()

    presidentApi.listSubmissions({}, controller.signal)
      .then(data => {
        if (controller.signal.aborted) return

        const items = Array.isArray(data)
          ? data
          : data.results || []

        setAllSubmissions(items)

        setEventId(previous => {
          const exists = items.some(
            item => String(item.event) === previous
          )

          if (exists) return previous

          return items.length
            ? String(items[0].event)
            : ''
        })

        setError('')
      })
      .catch(err => {
        if (
          err.name !== 'AbortError' &&
          !controller.signal.aborted
        ) {
          setError(err.message)
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })

    return () => controller.abort()
  }, [retry])

  useEffect(() => {
    if (!eventId) return

    const controller = new AbortController()

    presidentApi.getDashboard(
      eventId,
      controller.signal
    )
      .then(data => {
        if (!controller.signal.aborted) {
          setDashboard(data)
          setDashboardError('')
        }
      })
      .catch(err => {
        if (
          err.name !== 'AbortError' &&
          !controller.signal.aborted
        ) {
          setDashboardError(err.message)
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setDashboardLoading(false)
        }
      })

    return () => controller.abort()
  }, [eventId, retry])

  function refresh() {
    setLoading(true)
    setDashboardLoading(true)
    setError('')
    setDashboardError('')
    setDashboard(null)
    setRetry(value => value + 1)
  }

  function changeEvent(value) {
    setEventId(value)
    setDashboard(null)
    setDashboardLoading(true)
    setDashboardError('')
    setSearch('')
    setFilter('ALL')
  }

  const events = Array.from(
    new Map(
      allSubmissions.map(item => [
        String(item.event),
        {
          id: String(item.event),
          title: item.event_title,
        },
      ])
    ).values()
  )

  const eventSubmissions = allSubmissions.filter(
    item => String(item.event) === eventId
  )

  const filteredSubmissions = eventSubmissions
    .filter(item => {
      const text = [
        item.title,
        item.theme_name,
        item.reference,
        item.id,
      ].join(' ').toLowerCase()

      const matchesSearch = text.includes(
        search.trim().toLowerCase()
      )

      let matchesFilter = true

      if (filter === 'READY') {
        matchesFilter = item.ready_for_decision
      } else if (filter in DECISIONS) {
        matchesFilter = item.decision === filter
      } else if (filter !== 'ALL') {
        matchesFilter = item.status === filter
      }

      return matchesSearch && matchesFilter
    })
    .sort(
      (a, b) =>
        Number(b.ready_for_decision) -
        Number(a.ready_for_decision)
    )

  const submissions = dashboard?.submissions || {}
  const assignments = dashboard?.assignments || {}
  const evaluation = dashboard?.evaluation || {}

  const workload = dashboard?.reviewer_workload || []
  const themes = dashboard?.themes || []

  const maximumWorkload = Math.max(
    1,
    ...workload.map(item => Number(item.total) || 0)
  )

  const progress = Math.max(
    0,
    Math.min(100, Number(evaluation.progress) || 0)
  )

  const statistics = [
    {
      label: 'Communications',
      value: submissions.total ?? '—',
      color: 'blue',
      number: '01',
    },
    {
      label: 'En évaluation',
      value: submissions.under_review ?? '—',
      color: 'purple',
      number: '02',
    },
    {
      label: 'Évaluations terminées',
      value: dashboard
        ? `${evaluation.completed_reviews} / ${evaluation.expected_reviews}`
        : '—',
      color: 'success',
      number: '03',
    },
    {
      label: 'Prêtes pour décision',
      value: evaluation.ready_for_decision ?? '—',
      color: 'warning',
      number: '04',
    },
    {
      label: 'Évaluations en retard',
      value: assignments.overdue ?? '—',
      color: 'danger',
      number: '05',
    },
    {
      label: 'Score moyen',
      value: formatScore(evaluation.average_score),
      color: 'blue',
      number: '06',
    },
  ]

  if (selectedSubmission) {
  return (
    <SubmissionReviewDetail
      key={selectedSubmission.id}
      submission={selectedSubmission}
      onBack={() => {
        setSelectedSubmission(null)
        refresh()
      }}
    />
  )
}

  return (
    <div className="m3-app m3-president">
      <header className="m3-president-nav">
        <div className="m3-container">
          <div className="m3-president-brand">
            <span>U</span>

            <div>
              <h2>UniScience</h2>
              <small>Espace président du comité</small>
            </div>
          </div>

          {onBack && (
            <button
              type="button"
              className="m3-btn m3-btn-outline"
              onClick={onBack}
            >
              ← Retour
            </button>
          )}
        </div>
      </header>

      <main className="m3-container m3-president-main">
        <section className="m3-president-hero">
          <span className="m3-president-eyebrow">
            SCIENTIFIC MANAGEMENT CENTER
          </span>

          <h1>Pilotage scientifique</h1>

          <p>
            Supervisez les communications, les évaluations
            et les décisions de votre comité scientifique.
          </p>

          <div className="m3-president-event-select">
            <label htmlFor="president-event">
              Manifestation scientifique
            </label>

            <select
              id="president-event"
              className="m3-input"
              value={eventId}
              disabled={loading || events.length === 0}
              onChange={event => changeEvent(event.target.value)}
            >
              {!events.length && (
                <option value="">
                  Aucune manifestation disponible
                </option>
              )}

              {events.map(event => (
                <option
                  key={event.id}
                  value={event.id}
                >
                  {event.title}
                </option>
              ))}
            </select>
          </div>
        </section>

        {loading && (
          <div className="m3-empty" role="status">
            <div className="m3-spinner" />
            Chargement des communications...
          </div>
        )}

        {error && (
          <div className="m3-error" role="alert">
            <p>{error}</p>

            <button
              type="button"
              className="m3-btn m3-btn-outline"
              onClick={refresh}
            >
              Réessayer
            </button>
          </div>
        )}

        {!loading && !error && !eventId && (
          <section className="m3-card m3-empty">
            <h3>Aucune communication disponible</h3>

            <p>
              Les communications des manifestations
              que vous présidez apparaîtront ici.
            </p>

            <button
              type="button"
              className="m3-btn m3-btn-outline"
              onClick={refresh}
            >
              Actualiser
            </button>
          </section>
        )}

        {!loading && !error && eventId && (
          <>
            {dashboardError && (
              <div className="m3-error" role="alert">
                {dashboardError}

                <button
                  type="button"
                  className="m3-btn m3-btn-outline"
                  onClick={refresh}
                >
                  Réessayer
                </button>
              </div>
            )}

            {(dashboardLoading || (!dashboard && !dashboardError)) && (
              <div className="m3-empty" role="status">
                Chargement des indicateurs...
              </div>
            )}

            {dashboard && !dashboardError && (
              <>
                <section className="m3-president-stats">
                  {statistics.map(stat => (
                    <StatCard
                      key={stat.label}
                      {...stat}
                    />
                  ))}
                </section>

                <section className="m3-president-analytics">
                  <article className="m3-card m3-president-panel">
                    <h2>Progression scientifique</h2>

                    <div className="m3-president-ring-area">
                      <div
                        className="m3-president-ring"
                        style={{
                          background: `conic-gradient(
                            #6366f1 ${progress}%,
                            #e2e8f0 0
                          )`,
                        }}
                      >
                        <div>
                          <strong>
                            {progress.toFixed(1)}%
                          </strong>

                          <small>Évaluations</small>
                        </div>
                      </div>

                      <div className="m3-president-ring-info">
                        <strong>
                          {evaluation.completed_reviews}
                          {' / '}
                          {evaluation.expected_reviews}
                        </strong>

                        <p className="m3-muted">
                          Évaluations terminées
                        </p>

                        <p>
                          En retard : {assignments.overdue}
                        </p>
                      </div>
                    </div>

                    <div className="m3-president-panel-footer">
                      <small>Date limite d'évaluation</small>

                      <strong>
                        {formatDate(
                          dashboard.event?.review_deadline
                        )}
                      </strong>
                    </div>
                  </article>

                  <article className="m3-card m3-president-panel">
                    <h2>Décisions scientifiques</h2>

                    {[
                      {
                        label: 'Acceptées',
                        value: submissions.accepted,
                        color: 'success',
                      },
                      {
                        label: 'Refusées',
                        value: submissions.rejected,
                        color: 'danger',
                      },
                      {
                        label: 'Révisions mineures',
                        value: submissions.minor_revision,
                        color: 'warning',
                      },
                      {
                        label: 'Décisions en attente',
                        value:
                          Number(submissions.total || 0) -
                          Number(submissions.decided || 0),
                        color: 'neutral',
                      },
                    ].map(item => (
                      <div
                        className="m3-president-decision-row"
                        key={item.label}
                      >
                        <span>{item.label}</span>

                        <span
                          className={`m3-president-badge ${item.color}`}
                        >
                          {item.value ?? 0}
                        </span>
                      </div>
                    ))}
                  </article>

                  <article className="m3-card m3-president-panel">
                    <h2>Charge de travail des reviewers</h2>

                    <p className="m3-muted">
                      Attributions et évaluations terminées
                    </p>

                    {workload.length === 0 && (
                      <p className="m3-muted">
                        Aucune attribution disponible.
                      </p>
                    )}

                    {workload.map(item => (
                      <div
                        className="m3-president-workload"
                        key={item.reviewer_id}
                      >
                        <div className="m3-president-workload-label">
                          <div>
                            <strong>
                              {item.reviewer__user__username}
                            </strong>

                            <small>
                              {item.reviewer__affiliation__name}
                            </small>
                          </div>

                          <strong>
                            {item.completed} / {item.total}
                          </strong>
                        </div>

                        <div className="m3-president-workload-track">
                          <div
                            className="m3-president-workload-assigned"
                            style={{
                              width: `${
                                Number(item.total) /
                                maximumWorkload * 100
                              }%`,
                            }}
                          />

                          <div
                            className="m3-president-workload-completed"
                            style={{
                              width: `${
                                Number(item.completed) /
                                maximumWorkload * 100
                              }%`,
                            }}
                          />
                        </div>

                        {Number(item.overdue) > 0 && (
                          <small className="m3-president-overdue">
                            {item.overdue} évaluation(s) en retard
                          </small>
                        )}
                      </div>
                    ))}

                    <div className="m3-president-legend">
                      <span>
                        <i className="assigned" />
                        Attribuées
                      </span>

                      <span>
                        <i className="completed" />
                        Terminées
                      </span>
                    </div>
                  </article>

                  <article className="m3-card m3-president-panel">
                    <h2>Répartition par thématique</h2>

                    {themes.length === 0 && (
                      <p className="m3-muted">
                        Aucune communication disponible.
                      </p>
                    )}

                    {themes.map(theme => (
                      <div
                        className="m3-president-theme-row"
                        key={theme.theme_id}
                      >
                        <div className="m3-president-progress-label">
                          <strong>{theme.theme__name}</strong>

                          <span>{theme.total} article(s)</span>
                        </div>

                        <ProgressBar
                          value={
                            Number(submissions.total) > 0
                              ? Number(theme.total) /
                                Number(submissions.total) * 100
                              : 0
                          }
                        />

                        <small className="m3-muted">
                          Évaluées : {theme.reviewed}
                          {' · '}
                          Acceptées : {theme.accepted}
                        </small>
                      </div>
                    ))}
                  </article>
                </section>
              </>
            )}

            <section className="m3-president-toolbar">
              <div>
                <h2>Gestion des communications</h2>

                <p className="m3-muted">
                  {filteredSubmissions.length} communication(s)
                </p>
              </div>

              <button
                type="button"
                className="m3-btn m3-btn-outline"
                onClick={refresh}
              >
                ↻ Actualiser
              </button>
            </section>

            <section className="m3-president-filters">
              <input
                type="search"
                className="m3-input"
                aria-label="Rechercher une communication"
                placeholder="Rechercher par titre, thème ou référence..."
                value={search}
                onChange={event => setSearch(event.target.value)}
              />

              <select
                className="m3-input"
                aria-label="Filtrer les communications"
                value={filter}
                onChange={event => setFilter(event.target.value)}
              >
                <option value="ALL">Tous les statuts</option>
                <option value="SUBMITTED">Soumises</option>
                <option value="UNDER_REVIEW">En évaluation</option>
                <option value="REVIEWED">Évaluées</option>
                <option value="READY">Prêtes pour décision</option>
                <option value="DECIDED">Décisions rendues</option>
                <option value="ACCEPTED">Acceptées</option>
                <option value="REJECTED">Refusées</option>
                <option value="MINOR_REVISION">
                  Révisions mineures
                </option>
              </select>
            </section>

            {filteredSubmissions.length === 0 && (
              <section className="m3-card m3-empty">
                <h3>Aucune communication correspondante</h3>

                <button
                  type="button"
                  className="m3-btn m3-btn-outline"
                  onClick={() => {
                    setSearch('')
                    setFilter('ALL')
                  }}
                >
                  Réinitialiser les filtres
                </button>
              </section>
            )}

            <section className="m3-president-list">
              {filteredSubmissions.map(submission => (
                <SubmissionCard
                key={submission.id}
                submission={submission}
                onSelect={setSelectedSubmission}
                />
              ))}
            </section>
          </>
        )}
      </main>

      <footer className="m3-president-footer">
        UniScience · Pilotage scientifique · BitHack 2.0
      </footer>
    </div>
  )
}
