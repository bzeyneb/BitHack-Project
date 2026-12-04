
import { useEffect, useState } from 'react'
import { reviewerApi } from '../../api/m3Api'
import ReviewForm from './ReviewForm'
import '../../styles/m3.css'
import '../../styles/reviewer-dashboard.css'

const STATUS = {
  ASSIGNED: {
    label: 'À évaluer',
    color: 'warning',
  },
  IN_PROGRESS: {
    label: 'En cours',
    color: 'purple',
  },
  COMPLETED: {
    label: 'Terminée',
    color: 'success',
  },
}

function formatDate(value) {
  if (!value) return '—'

  return new Date(value).toLocaleDateString('fr-FR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function isOverdue(assignment) {
  return (
    assignment.status !== 'COMPLETED' &&
    assignment.deadline &&
    new Date(assignment.deadline).getTime() < Date.now()
  )
}

function getDeadlineLabel(assignment) {
  if (assignment.status === 'COMPLETED') {
    return 'Évaluation terminée'
  }

  if (!assignment.deadline) {
    return 'Aucune échéance définie'
  }

  const remaining =
    new Date(assignment.deadline).getTime() - Date.now()

  if (remaining < 0) {
    return 'Date limite dépassée'
  }

  const hours = Math.ceil(remaining / 3600000)

  if (hours <= 24) {
    return `${hours} heure(s) restante(s)`
  }

  return `${Math.ceil(hours / 24)} jour(s) restant(s)`
}

function AssignmentCard({ assignment, onReview }) {
  const [expanded, setExpanded] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')

  const paper = assignment.submission
  const overdue = isOverdue(assignment)

  const status = STATUS[assignment.status] || {
    label: assignment.status,
    color: 'neutral',
  }

  async function downloadPaper() {
    setDownloading(true)
    setError('')

    try {
      await reviewerApi.downloadAnonymousPaper(
        assignment.id
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setDownloading(false)
    }
  }

  return (
    <article className="m3-card m3-reviewer-paper">
      <div className="m3-reviewer-paper-header">
        <div className="m3-reviewer-paper-icon">
          PDF
        </div>

        <div className="m3-reviewer-paper-info">
          <span className="m3-reviewer-theme">
            {paper.theme_name}
          </span>

          <h3>{paper.title}</h3>

          <p className="m3-muted">
            {assignment.event_title}
          </p>
        </div>

        <span
          className={`m3-reviewer-badge ${
            overdue ? 'danger' : status.color
          }`}
        >
          {overdue ? 'En retard' : status.label}
        </span>
      </div>

      <div className="m3-reviewer-meta">
        <div>
          <small>Date d'attribution</small>
          <strong>
            {formatDate(assignment.assigned_at)}
          </strong>
        </div>

        <div>
          <small>Date limite d'évaluation</small>
          <strong>
            {formatDate(assignment.deadline)}
          </strong>
        </div>

        <div>
          <small>Version</small>
          <strong>V{paper.version}</strong>
        </div>
      </div>

      <div
        className={`m3-reviewer-deadline ${
          overdue ? 'is-overdue' : ''
        }`}
      >
        <strong>
          {getDeadlineLabel(assignment)}
        </strong>
      </div>

      <div className="m3-reviewer-security">
        <div className="m3-reviewer-security-icon">
          ✓
        </div>

        <div>
          <strong>Évaluation en double aveugle</strong>

          <p>
            Les informations d'identification des auteurs
            ne sont pas affichées. Seule la version
            anonymisée est accessible.
          </p>
        </div>
      </div>

      {expanded && (
        <section className="m3-reviewer-details">
          <h4>Résumé scientifique</h4>

          <p>{paper.abstract}</p>

          <h4>Mots-clés</h4>

          <div className="m3-reviewer-keywords">
            {(paper.keywords || '')
              .split(',')
              .filter(keyword => keyword.trim())
              .map((keyword, index) => (
                <span key={index}>
                  {keyword.trim()}
                </span>
              ))}
          </div>
        </section>
      )}

      {error && (
        <div className="m3-error" role="alert">
          {error}
        </div>
      )}

      <div className="m3-reviewer-actions">
        <button
          type="button"
          className="m3-btn m3-btn-outline"
          onClick={() => setExpanded(value => !value)}
          aria-expanded={expanded}
        >
          {expanded
            ? 'Masquer le résumé'
            : 'Voir le résumé'}
        </button>

        <button
          type="button"
          className="m3-btn m3-btn-outline"
          disabled={downloading}
          onClick={downloadPaper}
        >
          {downloading
            ? 'Téléchargement...'
            : '↓ PDF anonyme'}
        </button>

        <button
          type="button"
          className="m3-btn m3-btn-primary"
          disabled={
            typeof onReview !== 'function' ||
            Boolean(overdue)
          }
          onClick={() => onReview?.(assignment)}
        >
          {assignment.status === 'COMPLETED'
            ? 'Consulter mon évaluation'
            : 'Évaluer l’article →'}
        </button>
      </div>

      {overdue && (
        <p className="m3-muted">
          La date limite est dépassée.
          Contactez le président du comité scientifique.
        </p>
      )}
    </article>
  )
}

export default function ReviewerDashboard({
  onBack,
})  {
  const [assignments, setAssignments] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [retry, setRetry] = useState(0)
  const [selectedAssignment, setSelectedAssignment] = useState(null)

  useEffect(() => {
    const controller = new AbortController()

    reviewerApi.listAssignments(controller.signal)
      .then(data => {
        if (!controller.signal.aborted) {
          setAssignments(
            Array.isArray(data)
              ? data
              : data.results || []
          )

          setError('')
        }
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

  function refresh() {
    setLoading(true)
    setError('')
    setRetry(value => value + 1)
  }

  const completed = assignments.filter(
    item => item.status === 'COMPLETED'
  ).length

  const pending = assignments.filter(
    item =>
      item.status !== 'COMPLETED' &&
      !isOverdue(item)
  ).length

  const overdue = assignments.filter(
    item => isOverdue(item)
  ).length

  const progress = assignments.length
    ? Math.round(
        completed / assignments.length * 100
      )
    : 0

  const statistics = [
    {
      label: 'Articles attribués',
      value: assignments.length,
      color: 'blue',
      icon: '01',
      filter: 'ALL',
    },
    {
      label: 'À évaluer',
      value: pending,
      color: 'warning',
      icon: '02',
      filter: 'PENDING',
    },
    {
      label: 'Terminées',
      value: completed,
      color: 'success',
      icon: '03',
      filter: 'COMPLETED',
    },
    {
      label: 'En retard',
      value: overdue,
      color: 'danger',
      icon: '04',
      filter: 'OVERDUE',
    },
  ]

  const filteredAssignments = assignments
    .filter(item => {
      const text = [
        item.submission?.title,
        item.submission?.theme_name,
        item.event_title,
      ].join(' ').toLowerCase()

      const matchesSearch = text.includes(
        search.trim().toLowerCase()
      )

      let matchesFilter = true

      if (filter === 'PENDING') {
        matchesFilter =
          item.status !== 'COMPLETED' &&
          !isOverdue(item)
      } else if (filter === 'OVERDUE') {
        matchesFilter = isOverdue(item)
      } else if (filter !== 'ALL') {
        matchesFilter = item.status === filter
      }

      return matchesSearch && matchesFilter
    })
    .sort((a, b) => {
      const completedA =
        Number(a.status === 'COMPLETED')

      const completedB =
        Number(b.status === 'COMPLETED')

      if (completedA !== completedB) {
        return completedA - completedB
      }

      return (
        new Date(a.deadline).getTime() -
        new Date(b.deadline).getTime()
      )
    })

    if (selectedAssignment) {
  return (
    <ReviewForm
      key={selectedAssignment.id}
      assignment={selectedAssignment}
      onBack={() => {
        setSelectedAssignment(null)
        refresh()
      }}
      onSuccess={() => {
        setSelectedAssignment(null)
        refresh()
      }}
    />
  )
}

  return (
    <div className="m3-app m3-reviewer">
      <header className="m3-reviewer-nav">
        <div className="m3-container">
          <div className="m3-reviewer-brand">
            <span>U</span>

            <div>
              <h2>UniScience</h2>
              <small>Espace évaluateur</small>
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

      <main className="m3-container m3-reviewer-main">
        <section className="m3-reviewer-hero">
          <div>
            <span className="m3-reviewer-eyebrow">
              COMITÉ SCIENTIFIQUE · PEER REVIEW
            </span>

            <h1>Mes évaluations scientifiques</h1>

            <p>
              Contribuez à la qualité de la recherche
              grâce à une évaluation rigoureuse,
              équitable et confidentielle.
            </p>
          </div>

          <div className="m3-reviewer-progress">
            <span>Progression globale</span>

            <strong>
              {loading || error ? '—' : `${progress}%`}
            </strong>

            <div className="m3-reviewer-progress-track">
              <div
                style={{
                  width: `${loading || error ? 0 : progress}%`,
                }}
              />
            </div>

            <small>
              {loading || error
                ? 'Chargement des données'
                : `${completed} / ${assignments.length} évaluations`}
            </small>
          </div>
        </section>

        <section className="m3-reviewer-stats">
          {statistics.map(stat => (
            <button
              type="button"
              key={stat.label}
              className={`m3-card m3-reviewer-stat ${
                filter === stat.filter
                  ? 'is-selected'
                  : ''
              }`}
              onClick={() => setFilter(stat.filter)}
              aria-pressed={filter === stat.filter}
            >
              <span
                className={`m3-reviewer-stat-icon ${stat.color}`}
              >
                {stat.icon}
              </span>

              <strong>
                {loading || error ? '—' : stat.value}
              </strong>

              <span>{stat.label}</span>
            </button>
          ))}
        </section>

        <section className="m3-reviewer-toolbar">
          <div>
            <h2>Communications attribuées</h2>

            {!loading && !error && (
              <p className="m3-muted">
                {filteredAssignments.length}
                {' '}communication(s)
              </p>
            )}
          </div>

          <button
            type="button"
            className="m3-btn m3-btn-outline"
            disabled={loading}
            onClick={refresh}
          >
            ↻ Actualiser
          </button>
        </section>

        <section className="m3-reviewer-filters">
          <input
            type="search"
            className="m3-input"
            placeholder="Rechercher par titre, thème ou événement..."
            aria-label="Rechercher une communication"
            value={search}
            onChange={e => setSearch(e.target.value)}
          />

          <select
            className="m3-input"
            aria-label="Filtrer les évaluations"
            value={filter}
            onChange={e => setFilter(e.target.value)}
          >
            <option value="ALL">
              Tous les statuts
            </option>

            <option value="PENDING">
              À évaluer
            </option>

            <option value="ASSIGNED">
              Attribuées
            </option>

            <option value="IN_PROGRESS">
              En cours
            </option>

            <option value="COMPLETED">
              Terminées
            </option>

            <option value="OVERDUE">
              En retard
            </option>
          </select>
        </section>

        {loading && (
          <div className="m3-empty" role="status">
            <div className="m3-spinner" />

            Chargement de vos évaluations...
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

        {!loading && !error &&
          filteredAssignments.length === 0 && (
            <section className="m3-card m3-empty">
              <h3>Aucune communication à afficher</h3>

              <p>
                {assignments.length === 0
                  ? "Aucune communication ne vous a encore été attribuée."
                  : 'Aucun résultat ne correspond à vos filtres.'}
              </p>

              {assignments.length > 0 && (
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
              )}
            </section>
          )}

        {!loading && !error && (
          <section className="m3-reviewer-list">
            {filteredAssignments.map(assignment => (
              <AssignmentCard
               key={assignment.id}
               assignment={assignment}
               onReview={setSelectedAssignment}
               />
            ))}
          </section>
        )}
      </main>

      <footer className="m3-reviewer-footer">
        UniScience · Comité scientifique · BitHack 2.0
      </footer>
    </div>
  )
}
