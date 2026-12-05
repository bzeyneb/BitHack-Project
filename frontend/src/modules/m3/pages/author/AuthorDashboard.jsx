
import { useEffect, useState } from 'react'
import { authorApi } from '../../api/m3Api'
import '../../styles/m3.css'
import '../../styles/author-dashboard.css'

const LANGUAGE_LABELS = {
  FR: 'Fran\u00e7ais',
  EN: 'English',
  AR: 'Arabe',
}

const FORMAT_LABELS = {
  ORAL: 'Pr\u00e9sentation orale',
  POSTER: 'Poster scientifique',
}

const RECOMMENDATION_LABELS = {
  ACCEPT_ORAL: 'Acceptation orale',
  ACCEPT_POSTER: 'Acceptation poster',
  MINOR_REVISION: 'R\u00e9vision mineure',
  REJECT: 'Refus',
}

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
    label: 'Évaluation terminée',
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

  return new Date(value).toLocaleDateString('fr-FR', {
    day: 'numeric',
    month: 'long',
    year: 'numeric',
  })
}

function getStatus(submission) {
  if (submission.is_withdrawn) {
    return {
      label: 'Retir\u00e9e du programme',
      color: 'danger',
    }
  }

  if (
    submission.decision === 'ACCEPTED' &&
    submission.accepted_format
  ) {
    return {
      label: submission.accepted_format === 'ORAL'
        ? 'Accept\u00e9e - Oral'
        : 'Accept\u00e9e - Poster',
      color: 'success',
    }
  }

  if (submission.decision !== 'PENDING') {
    return DECISIONS[submission.decision] ||
      STATUS[submission.status]
  }

  return STATUS[submission.status] || {
    label: submission.status,
    color: 'neutral',
  }
}

function SubmissionTimeline({ submission }) {
  const current = {
    SUBMITTED: 0,
    UNDER_REVIEW: 1,
    REVIEWED: 2,
    DECIDED: 3,
  }[submission.status] ?? 0

  const steps = [
    'Soumission',
    'Évaluation',
    'Évaluée',
    'Décision',
  ]

  return (
    <div className="m3-author-timeline">
      {steps.map((label, index) => (
        <div
          key={label}
          className={`m3-author-timeline-step ${
            index <= current ? 'is-completed' : ''
          }`}
        >
          <span>
            {index <= current ? '✓' : index + 1}
          </span>

          <small>{label}</small>
        </div>
      ))}
    </div>
  )
}

function EvaluationReport({ report }) {
  if (!report) return null

  const evaluation = report.evaluation
  const decision = report.decision

  const score = Number(evaluation?.average_score)
  const hasScore =
    evaluation?.average_score != null &&
    Number.isFinite(score)

  const decisionStyle = DECISIONS[decision?.value]

  return (
    <section className="m3-author-report">
      <div className="m3-author-report-header">
        <div>
          <h3>Rapport d'évaluation anonyme</h3>
          <p className="m3-muted">
            Évaluation scientifique en double aveugle
          </p>
        </div>

        <span
          className={`m3-author-status ${
            decisionStyle?.color || 'neutral'
          }`}
        >
          {decision?.label}
        </span>
      </div>

      {hasScore && (
        <div className="m3-author-score">
          <span>Score scientifique moyen</span>

          <strong>
            {score.toFixed(2)}
            <small> / 100</small>
          </strong>

          <div className="m3-author-score-track">
            <div
              style={{
                width: `${Math.min(100, Math.max(0, score))}%`,
              }}
            />
          </div>

          <p>
            {evaluation.completed_reviews} /
            {' '}
            {evaluation.required_reviews}
            {' '}évaluations terminées
          </p>
        </div>
      )}

      <div className="m3-author-decision">
        <h4>Décision du comité scientifique</h4>
        <p>{decision?.message}</p>

        {decision?.accepted_format && (
          <p>
            <strong>Format accepte : </strong>
            {FORMAT_LABELS[decision.accepted_format]
              || decision.accepted_format}
          </p>
        )}

        <small>
          {formatDate(decision?.decided_at)}
        </small>
      </div>

      {(report.reviews || []).map((review, index) => (
        <article
          className="m3-author-review"
          key={index}
        >
          <div className="m3-author-review-heading">
            <h4>Évaluateur anonyme {index + 1}</h4>

            <strong>
              {review.global_score} / 100
            </strong>
          </div>

          <p>
            <strong>Recommandation : </strong>
            {RECOMMENDATION_LABELS[review.recommendation]
              || 'Non renseignee'}
          </p>

          <div className="m3-author-criteria">
            {(evaluation?.criteria || []).map(criterion => (
              <div key={criterion.name}>
                <span>
                  {criterion.name}
                  {' '}({criterion.weight}%)
                </span>

                <strong>
                  {review.scores?.[criterion.name] ?? '—'}
                  {' '}/ 100
                </strong>
              </div>
            ))}
          </div>

          <h4>Commentaires scientifiques</h4>

          <p className="m3-author-comment">
            {review.author_comment}
          </p>
        </article>
      ))}

      <div className="m3-author-privacy">
        Les identités des évaluateurs et les commentaires
        confidentiels du comité ne sont pas affichés.
      </div>
    </section>
  )
}

function SubmissionCard({ submission, onRevised }) {
  const [expanded, setExpanded] = useState(false)
  const [report, setReport] = useState(null)
  const [showReport, setShowReport] = useState(false)
  const [loadingReport, setLoadingReport] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')

  const status = getStatus(submission)

  async function downloadReceipt() {
    setDownloading(true)
    setError('')

    try {
      await authorApi.downloadReceipt(
        submission.id,
        submission.reference
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setDownloading(false)
    }
  }

  async function openReport() {
    if (showReport) {
      setShowReport(false)
      return
    }

    if (report) {
      setShowReport(true)
      return
    }

    setLoadingReport(true)
    setError('')

    try {
      const data = await authorApi.getReport(submission.id)

      setReport(data)
      setShowReport(true)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingReport(false)
    }
  }

  return (
    <article className="m3-card m3-author-submission">
      <div className="m3-author-submission-header">
        <div className="m3-author-paper-icon">
          DOC
        </div>

        <div className="m3-author-paper-info">
          <span className="m3-author-theme">
            {submission.theme_name}
          </span>

          <h3>{submission.title}</h3>

          <p className="m3-muted">
            {submission.event_title}
          </p>
        </div>

        <span className={`m3-author-status ${status.color}`}>
          {status.label}
        </span>
      </div>

      <div className="m3-author-meta">
        <div>
          <small>Date de soumission</small>
          <strong>
            {formatDate(submission.submitted_at)}
          </strong>
        </div>

        <div>
          <small>Auteurs</small>
          <strong>{submission.authors?.length || 0}</strong>
        </div>

        <div>
          <small>Version</small>
          <strong>V{submission.version}</strong>
        </div>
      </div>

      <div className="m3-author-meta">
        <div>
          <small>Langue</small>
          <strong>
            {LANGUAGE_LABELS[submission.language] || '-'}
          </strong>
        </div>

        <div>
          <small>Format souhaite</small>
          <strong>
            {FORMAT_LABELS[submission.preferred_format] || '-'}
          </strong>
        </div>

        {submission.accepted_format && (
          <div>
            <small>Format accepte</small>
            <strong>
              {FORMAT_LABELS[submission.accepted_format]}
            </strong>
          </div>
        )}
      </div>

      {submission.is_withdrawn && (
        <div className="m3-error" role="status">
          <strong>Communication retiree du programme</strong>
          <p>
            {submission.withdrawal_reason
              || 'Contactez le comite organisateur.'}
          </p>
        </div>
      )}

      {submission.decision === 'ACCEPTED' &&
        !submission.is_withdrawn && (
          <div className="m3-wizard-notice">
            <strong>Prochaine etape : inscription</strong>
            <p>
              Au moins un auteur doit finaliser son
              inscription avant la date limite pour
              maintenir la communication au programme.
            </p>
          </div>
        )}

      <SubmissionTimeline submission={submission} />

      <div className="m3-author-reference">
        <small>Référence de soumission</small>
        <span>{submission.reference}</span>
      </div>

      {error && (
        <div className="m3-error" role="alert">
          {error}
        </div>
      )}

      <div className="m3-author-card-actions">
        <button
          type="button"
          className="m3-btn m3-btn-outline"
          onClick={() => setExpanded(value => !value)}
          aria-expanded={expanded}
        >
          {expanded ? 'Masquer les détails' : 'Voir les détails'}
        </button>

        <button
          type="button"
          className="m3-btn m3-btn-outline"
          disabled={downloading}
          onClick={downloadReceipt}
        >
          {downloading
            ? 'Téléchargement...'
            : '↓ Accusé de réception'}
        </button>

        {submission.status === 'DECIDED' && (
          <button
            type="button"
            className="m3-btn m3-btn-primary"
            disabled={loadingReport}
            onClick={openReport}
            aria-expanded={showReport}
          >
            {loadingReport
              ? 'Chargement...'
              : showReport
                ? 'Masquer le rapport'
                : "Rapport d'évaluation →"}
          </button>
        )}
      </div>

      {expanded && (
        <section className="m3-author-details">
          <h4>Résumé scientifique</h4>
          <p>{submission.abstract}</p>

          <h4>Mots-clés</h4>

          <div className="m3-author-keywords">
            {(submission.keywords || '')
              .split(',')
              .filter(keyword => keyword.trim())
              .map((keyword, index) => (
                <span key={index}>
                  {keyword.trim()}
                </span>
              ))}
          </div>

          <h4>Auteurs et affiliations</h4>

          {(submission.authors || []).map(author => (
            <div
              className="m3-author-person"
              key={author.id}
            >
              <strong>{author.full_name}</strong>
              <span>{author.institution_name}</span>
            </div>
          ))}
        </section>
      )}

      {submission.can_revise && (
        <RevisionForm submission={submission} onSent={onRevised} />
      )}

      {showReport && (
        <EvaluationReport report={report} />
      )}
    </article>
  )
}

function RevisionForm({ submission, onSent }) {
  const [files, setFiles] = useState({})
  const [note, setNote] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  async function send(event) {
    event.preventDefault()
    setSending(true)
    setError('')

    try {
      await authorApi.submitRevision(submission.id, { ...files, note })
      onSent()
    } catch (err) {
      const details = err.details
        ? Object.values(err.details).flat().join(' ')
        : ''
      setError(details || err.message)
      setSending(false)
    }
  }

  const pick = name => event =>
    setFiles(previous => ({ ...previous, [name]: event.target.files[0] }))

  return (
    <form className="m3-wizard-notice" onSubmit={send}>
      <strong>Déposer la version révisée</strong>
      <p>
        <label>
          PDF original corrigé{' '}
          <input type="file" accept="application/pdf" required onChange={pick('original_file')} />
        </label>
      </p>
      <p>
        <label>
          PDF anonymisé corrigé{' '}
          <input type="file" accept="application/pdf" required onChange={pick('anonymous_file')} />
        </label>
      </p>
      <p>
        <label>
          Corrections apportées
          <textarea className="m3-input" rows={3} required maxLength={1000} value={note} onChange={event => setNote(event.target.value)} />
        </label>
      </p>
      {error && <div className="m3-error" role="alert">{error}</div>}
      <button type="submit" className="m3-btn m3-btn-primary" disabled={sending}>
        {sending ? 'Envoi...' : 'Envoyer la version révisée'}
      </button>
    </form>
  )
}

export default function AuthorDashboard({ onBack }) {
  const [submissions, setSubmissions] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [retry, setRetry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    authorApi.listSubmissions(controller.signal)
      .then(data => {
        if (!controller.signal.aborted) {
          setSubmissions(
            Array.isArray(data) ? data : data.results || []
          )
          setError('')
        }
      })
      .catch(err => {
        if (err.name !== 'AbortError') {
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

  const statistics = [
    {
      label: 'Mes communications',
      value: submissions.length,
      icon: '01',
      color: 'blue',
      filter: 'ALL',
    },
    {
      label: 'En attente',
      value: submissions.filter(
        item => item.status === 'SUBMITTED'
      ).length,
      icon: '02',
      color: 'warning',
      filter: 'SUBMITTED',
    },
    {
      label: 'En évaluation',
      value: submissions.filter(
        item => item.status === 'UNDER_REVIEW'
      ).length,
      icon: '03',
      color: 'purple',
      filter: 'UNDER_REVIEW',
    },
    {
      label: 'Acceptées',
      value: submissions.filter(
        item => item.decision === 'ACCEPTED' &&
          !item.is_withdrawn
      ).length,
      icon: '04',
      color: 'success',
      filter: 'ACCEPTED',
    },
  ]

  const filteredSubmissions = submissions.filter(item => {
    const text = [
      item.title,
      item.event_title,
      item.theme_name,
      item.reference,
    ].join(' ').toLowerCase()

    const matchesSearch = text.includes(
      search.trim().toLowerCase()
    )

    const matchesFilter =
      filter === 'ALL' ||
      item.status === filter ||
      (filter === 'WITHDRAWN' && item.is_withdrawn) ||
      (item.decision === filter && !item.is_withdrawn)

    return matchesSearch && matchesFilter
  })

  return (
    <div className="m3-app m3-author">
      <header className="m3-author-nav">
        <div className="m3-container">
          <div className="m3-author-brand">
            <span>U</span>

            <div>
              <h2>Chinguett</h2>
              <small>Espace chercheur</small>
            </div>
          </div>

          <button
            type="button"
            className="m3-btn m3-btn-outline"
            onClick={onBack}
          >
            ← Appels à communications
          </button>
        </div>
      </header>

      <main className="m3-container m3-author-main">
        <section className="m3-author-hero">
          <div>
            <span className="m3-author-eyebrow">
              RECHERCHE · SUIVI SCIENTIFIQUE
            </span>

            <h1>Mon espace chercheur</h1>

            <p>
              Suivez vos communications, consultez vos
              évaluations et retrouvez vos documents.
            </p>
          </div>

          <button
            type="button"
            className="m3-btn m3-btn-primary"
            onClick={onBack}
          >
            + Nouvelle communication
          </button>
        </section>

        <section className="m3-author-stats">
          {statistics.map(stat => (
            <button
              type="button"
              key={stat.label}
              className={`m3-card m3-author-stat ${
                filter === stat.filter ? 'is-selected' : ''
              }`}
              onClick={() => setFilter(stat.filter)}
              aria-pressed={filter === stat.filter}
            >
              <span className={`m3-author-stat-icon ${stat.color}`}>
                {stat.icon}
              </span>

              <strong>
                {loading || error ? '—' : stat.value}
              </strong>

              <span>{stat.label}</span>
            </button>
          ))}
        </section>

        <section className="m3-author-toolbar">
          <div>
            <h2>Mes communications</h2>

            {!loading && !error && (
              <p className="m3-muted">
                {filteredSubmissions.length}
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

        <section className="m3-author-filters">
          <input
            type="search"
            className="m3-input"
            aria-label="Rechercher une communication"
            placeholder="Rechercher par titre, thème ou référence..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />

          <select
            className="m3-input"
            aria-label="Filtrer les communications"
            value={filter}
            onChange={e => setFilter(e.target.value)}
          >
            <option value="ALL">Tous les statuts</option>
            <option value="SUBMITTED">Soumises</option>
            <option value="UNDER_REVIEW">En évaluation</option>
            <option value="REVIEWED">Évaluées</option>
            <option value="ACCEPTED">Acceptées</option>
            <option value="WITHDRAWN">Retirees du programme</option>
            <option value="REJECTED">Refusées</option>
            <option value="MINOR_REVISION">À réviser</option>
          </select>
        </section>

        {loading && (
          <div className="m3-empty" role="status">
            <div className="m3-spinner" />
            Chargement de vos communications...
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
          filteredSubmissions.length === 0 && (
            <section className="m3-card m3-empty">
              <h3>Aucune communication trouvée</h3>

              <p>
                {submissions.length === 0
                  ? "Vous n'avez pas encore soumis de communication."
                  : 'Aucun résultat ne correspond à vos filtres.'}
              </p>

              <button
                type="button"
                className="m3-btn m3-btn-primary"
                onClick={() => {
                  if (submissions.length === 0) {
                    onBack?.()
                  } else {
                    setSearch('')
                    setFilter('ALL')
                  }
                }}
              >
                {submissions.length === 0
                  ? 'Découvrir les appels à communications'
                  : 'Réinitialiser les filtres'}
              </button>
            </section>
          )}

        {!loading && !error && (
          <section className="m3-author-list">
            {filteredSubmissions.map(submission => (
              <SubmissionCard
                key={submission.id}
                submission={submission}
                onRevised={() => setRetry(value => value + 1)}
              />
            ))}
          </section>
        )}
      </main>

      <footer className="m3-author-footer">
        Chinguett · Espace chercheur · BitHack 2.0
      </footer>
    </div>
  )
}
