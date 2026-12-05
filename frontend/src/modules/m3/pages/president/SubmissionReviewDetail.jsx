
import { useEffect, useRef, useState } from 'react'
import { presidentApi } from '../../api/m3Api'
import MatchingExplanation from '../../components/MatchingExplanation'
import '../../styles/m3.css'
import '../../styles/president-dashboard.css'

const RECOMMENDATION_LABELS = {
  ACCEPT_ORAL: 'Acceptation orale',
  ACCEPT_POSTER: 'Acceptation poster',
  MINOR_REVISION: 'R\u00e9vision mineure',
  REJECT: 'Refus',
}

const FORMAT_LABELS = {
  ORAL: 'Pr\u00e9sentation orale',
  POSTER: 'Poster scientifique',
}

const LANGUAGE_LABELS = {
  FR: 'Fran\u00e7ais',
  EN: 'English',
  AR: 'Arabe',
}

const DECISIONS = [
  {
    value: 'ACCEPTED',
    label: 'Accepter',
    color: 'success',
    description: 'La communication est acceptée.',
  },
  {
    value: 'REJECTED',
    label: 'Refuser',
    color: 'danger',
    description: 'La communication est refusée.',
  },
  {
    value: 'MINOR_REVISION',
    label: 'Révision mineure',
    color: 'warning',
    description: 'Des corrections sont demandées.',
  },
]

const STATUS_COLORS = {
  SUBMITTED: 'warning',
  UNDER_REVIEW: 'purple',
  REVIEWED: 'blue',
  DECIDED: 'success',
  ASSIGNED: 'warning',
  IN_PROGRESS: 'purple',
  COMPLETED: 'success',
  CONFLICT: 'danger',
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
  const progress = Math.max(
    0,
    Math.min(100, Number(value) || 0)
  )

  return (
    <div
      className="m3-president-progress-track"
      role="progressbar"
      aria-label="Progression"
      aria-valuenow={progress}
      aria-valuemin={0}
      aria-valuemax={100}
    >
      <div style={{ width: `${progress}%` }} />
    </div>
  )
}

function StatusBadge({ status, label }) {
  return (
    <span
      className={`m3-president-badge ${
        STATUS_COLORS[status] || 'neutral'
      }`}
    >
      {label || status}
    </span>
  )
}

function ReviewCard({ assignment, index }) {
  const review = assignment.review

  return (
    <article className="m3-card m3-pd-review">
      <div className="m3-pd-review-header">
        <div className="m3-pd-reviewer">
          <div className="m3-pd-avatar">
            R{index + 1}
          </div>

          <div>
            <h3>{assignment.reviewer_name}</h3>

            <p className="m3-muted">
              {assignment.institution}
            </p>
          </div>
        </div>

        <StatusBadge
          status={assignment.status}
          label={assignment.status_label}
        />
      </div>

      <div className="m3-pd-meta">
        <div>
          <small>Date d'attribution</small>
          <strong>
            {formatDate(assignment.assigned_at)}
          </strong>
        </div>

        <div>
          <small>Date limite</small>
          <strong>
            {formatDate(assignment.deadline)}
          </strong>
        </div>
      </div>

      <MatchingExplanation
  explanation={assignment.matching_explanation}
/>

      {assignment.is_overdue && (
        <div className="m3-pd-notice danger">
          ⚠ Cette évaluation est en retard.
        </div>
      )}

      {assignment.status === 'CONFLICT' && (
        <div className="m3-pd-notice danger">
          <strong>Conflit d'interet declare</strong>

          <p>
            {assignment.conflict_reason || 'Motif non disponible.'}
          </p>

          <small>
            {formatDate(assignment.conflict_declared_at)}
          </small>

          <p>
            Affectation retiree du processus scientifique.
          </p>
        </div>
      )}

      {!review && assignment.status !== 'CONFLICT' && (
        <div className="m3-pd-notice neutral">
          L'évaluation scientifique n'a pas encore
          été soumise.
        </div>
      )}

      {review && (
        <>
          <div className="m3-pd-review-score">
            <div>
              <small>Score officiel pondéré</small>

              <strong>
                {formatScore(review.global_score)}
                <span> / 100</span>
              </strong>
            </div>

            <span className="m3-president-badge success">
              Évaluation enregistrée
            </span>
          </div>

          <div className="m3-pd-notice purple">
            <strong>Recommandation scientifique</strong>
            <p>
              {RECOMMENDATION_LABELS[review.recommendation]
                || 'Non renseignee'}
            </p>
          </div>

          <section className="m3-pd-criteria">
            <h4>Notes par critère scientifique</h4>

            {Object.entries(review.scores || {}).map(
              ([criterion, score]) => (
                <div
                  className="m3-pd-criterion"
                  key={criterion}
                >
                  <div className="m3-president-progress-label">
                    <span>{criterion}</span>

                    <strong>{score} / 100</strong>
                  </div>

                  <ProgressBar value={score} />
                </div>
              )
            )}
          </section>

          <div className="m3-pd-comment">
            <h4>Commentaire destiné à l'auteur</h4>

            <p>
              {review.author_comment ||
                'Aucun commentaire.'}
            </p>
          </div>

          <div className="m3-pd-comment confidential">
            <h4>🔒 Commentaire confidentiel</h4>

            <small>
              Réservé au comité scientifique.
              Non communiqué à l'auteur.
            </small>

            <p>
              {review.confidential_comment ||
                'Aucun commentaire confidentiel.'}
            </p>
          </div>

          <p className="m3-muted">
            Évaluation soumise le{' '}
            {formatDate(review.submitted_at)}
          </p>
        </>
      )}
    </article>
  )
}

function ReminderButton({ submissionId }) {
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)

  async function remind() {
    setBusy(true)
    try {
      const { sent } = await presidentApi.remindReviewers(submissionId)
      setMessage(sent ? `${sent} relance(s) envoyée(s).` : 'Déjà relancé il y a moins d’une heure.')
    } catch (err) {
      setMessage(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <p>
      <button type="button" disabled={busy} onClick={remind} style={{ padding: '10px 18px', borderRadius: 10, border: '1px solid #c7d5f5', background: '#fff', color: '#2563eb', fontWeight: 600, cursor: 'pointer' }}>
        Relancer les évaluateurs en attente
      </button>{' '}
      {message && <span role="status">{message}</span>}
    </p>
  )
}

export default function SubmissionReviewDetail({
  submission,
  onBack,
}) {
  const submissionId = submission?.id

  const [detail, setDetail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [success, setSuccess] = useState('')
  const [retry, setRetry] = useState(0)

  const [selectedDecision, setSelectedDecision] =
    useState('')

  const [acceptedFormat, setAcceptedFormat] = useState('')
  const [confirmed, setConfirmed] = useState(false)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)

  const actionLock = useRef(false)

  useEffect(() => {
    if (!submissionId) return

    const controller = new AbortController()

    presidentApi
      .getSubmission(
        submissionId,
        controller.signal
      )
      .then(data => {
        if (!controller.signal.aborted) {
          setDetail(data)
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
  }, [submissionId, retry])

  function refresh() {
    setLoading(true)
    setError('')
    setRetry(value => value + 1)
  }

  async function handleAssign() {
    if (
      actionLock.current ||
      !needsAssignment
    ) return

    actionLock.current = true
    setBusy(true)
    setActionError('')
    setSuccess('')

    try {
      const response =
        await presidentApi.assignReviewers(submissionId)

      setSuccess(
        response.message ||
        'Attribution effectuée avec succès.'
      )

      refresh()
    } catch (err) {
      setActionError(err.message)
    } finally {
      actionLock.current = false
      setBusy(false)
    }
  }

  async function handleDecision() {
    if (
      actionLock.current ||
      !detail?.ready_for_decision ||
      detail.decision !== 'PENDING' ||
      !selectedDecision ||
      (selectedDecision === 'ACCEPTED' && !acceptedFormat) ||
      !reason.trim() ||
      !confirmed
    ) return

    actionLock.current = true
    setBusy(true)
    setActionError('')
    setSuccess('')

    try {
      const response =
        await presidentApi.decideSubmission(
          submissionId,
          selectedDecision,
          selectedDecision === 'ACCEPTED'
            ? acceptedFormat
            : null,
          reason.trim()
        )

      setSuccess(
        response.message ||
        'Décision enregistrée avec succès.'
      )

      setSelectedDecision('')
      setAcceptedFormat('')
      setConfirmed(false)

      refresh()
    } catch (err) {
      setActionError(err.message)
    } finally {
      actionLock.current = false
      setBusy(false)
    }
  }

  const decided =
    detail?.decision &&
    detail.decision !== 'PENDING'

  const canDecide =
    detail?.ready_for_decision && !decided

  const assignments = detail?.assignments || []

  const conflicts = assignments.filter(
    item => item.status === 'CONFLICT'
  )

  const needsAssignment = Boolean(
    detail &&
    ['SUBMITTED', 'UNDER_REVIEW'].includes(detail.status) &&
    detail.decision === 'PENDING' &&
    detail.total_assignments < detail.required_reviews
  )

  const hasDivergence = detail?.divergence_detected === true

  const scoreGap = detail?.score_gap == null
    ? null
    : Number(detail.score_gap)

  const currentDecision = DECISIONS.find(
    item => item.value === detail?.decision
  )

  return (
    <div className="m3-app m3-president">
      <header className="m3-president-nav">
        <div className="m3-container">
          <div className="m3-president-brand">
            <span>U</span>

            <div>
              <h2>Chinguett</h2>
              <small>Dossier scientifique</small>
            </div>
          </div>

          <button
            type="button"
            className="m3-btn m3-btn-outline"
            disabled={busy}
            onClick={onBack}
          >
            ← Tableau de bord
          </button>
        </div>
      </header>

      <main className="m3-container m3-president-main">
        {!submissionId && (
          <div className="m3-error">
            Aucune communication sélectionnée.
          </div>
        )}

        {loading && submissionId && (
          <div className="m3-empty" role="status">
            <div className="m3-spinner" />
            Chargement du dossier scientifique...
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

        {success && (
          <div
            className="m3-pd-notice success"
            role="status"
          >
            ✓ {success}
          </div>
        )}

        {!loading && !error && detail && (
          <>
            <section className="m3-president-hero">
              <span className="m3-president-eyebrow">
                DOSSIER SCIENTIFIQUE ·
                COMMUNICATION #{detail.id}
              </span>

              <h1>{detail.title}</h1>

              <p>{detail.event_title}</p>

              <div className="m3-pd-hero-meta">
                <span>{detail.theme_name}</span>
                <span>Version {detail.version}</span>

                <StatusBadge
                  status={detail.status}
                  label={detail.status_label}
                />
              </div>

              <div className="m3-pd-hero-progress">
                <div className="m3-president-progress-label">
                  <span>Progression des évaluations</span>

                  <strong>
                    {detail.completed_reviews}
                    {' / '}
                    {detail.required_reviews}
                  </strong>
                </div>

                <ProgressBar value={detail.progress} />
              </div>
            </section>

            <section className="m3-president-stats">
              {[
                {
                  label: 'Score moyen',
                  value: formatScore(detail.average_score),
                },
                {
                  label: 'Reviewers attribués',
                  value: detail.total_assignments,
                },
                {
                  label: 'Évaluations terminées',
                  value: `${detail.completed_reviews} / ${detail.required_reviews}`,
                },
              ].map(item => (
                <article
                  className="m3-card m3-president-stat"
                  key={item.label}
                >
                  <strong>{item.value}</strong>
                  <span>{item.label}</span>
                </article>
              ))}
            </section>

            <section className="m3-card m3-pd-section">
              <h2>1. Informations de la communication</h2>

              <div className="m3-pd-meta">
                <div>
                  <small>Référence</small>
                  <strong>{detail.reference}</strong>
                </div>

                <div>
                  <small>Date de soumission</small>

                  <strong>
                    {formatDate(detail.submitted_at)}
                  </strong>
                </div>
              </div>

              <div className="m3-pd-meta">
                <div>
                  <small>Langue</small>
                  <strong>
                    {LANGUAGE_LABELS[detail.language] || '-'}
                  </strong>
                </div>

                <div>
                  <small>Format souhaite</small>
                  <strong>
                    {FORMAT_LABELS[detail.preferred_format] || '-'}
                  </strong>
                </div>
              </div>

              <h3>Résumé scientifique</h3>

              <p className="m3-pd-long-text">
                {detail.abstract}
              </p>

              <h3>Mots-clés</h3>

              <div className="m3-pd-keywords">
                {String(detail.keywords || '')
                  .split(/[,;]+/)
                  .filter(item => item.trim())
                  .map((keyword, index) => (
                    <span
                      className="m3-president-badge purple"
                      key={index}
                    >
                      {keyword.trim()}
                    </span>
                  ))}
              </div>
            </section>

            <section className="m3-card m3-pd-section">
              <h2>2. Auteurs et affiliations</h2>

              <div className="m3-pd-notice neutral">
                🔒 Informations réservées au président.
                Elles ne sont pas affichées aux reviewers.
              </div>

              {(detail.authors || []).map(author => (
                <div
                  className="m3-pd-author"
                  key={author.id || author.author_order}
                >
                  <span className="m3-pd-avatar">
                    {author.author_order}
                  </span>

                  <div>
                    <strong>{author.full_name}</strong>

                    <p>{author.email}</p>

                    <small className="m3-muted">
                      {author.institution_name}
                    </small>
                  </div>
                </div>
              ))}
            </section>

            <section className="m3-card m3-pd-section">
              <h2>3. Attribution intelligente</h2>

              <div className="m3-pd-notice purple">
                <strong>
                  AI-Powered Reviewer Matching
                </strong>

                <p>
                  Analyse de la pertinence scientifique,
                  de l'expertise, des conflits d'intérêts
                  et de la charge de travail.
                </p>
              </div>

              {needsAssignment ? (
                <>
                  <p className="m3-muted">
                    L'attribution est soumise aux règles
                    métier et aux dates de la manifestation.
                  </p>

                  <button
                    type="button"
                    className="m3-btn m3-btn-primary"
                    disabled={busy}
                    onClick={handleAssign}
                  >
                    {busy
                      ? 'Attribution en cours...'
                      : 'Lancer le Matching automatique →'}
                  </button>
                </>
              ) : (
                <div className="m3-pd-notice success">
                  ✓ {detail.total_assignments} reviewer(s)
                  attribué(s) à cette communication.
                </div>
              )}
            </section>

            <section className="m3-pd-section">
              <h2>4. Évaluations scientifiques</h2>

              <p className="m3-muted">
                {detail.completed_reviews} évaluation(s)
                terminée(s) sur {detail.required_reviews}.
              </p>

              {conflicts.length > 0 && (
                <div className="m3-pd-notice warning">
                  <strong>
                    {conflicts.length} conflit(s) declare(s)
                  </strong>

                  <p>
                    {detail.total_assignments} affectation(s) active(s)
                    sur {detail.required_reviews} requise(s).
                  </p>

                  <p>
                    Les affectations retirees ne comptent pas
                    dans la progression scientifique.
                  </p>

                  {needsAssignment && (
                    <p>
                      Un remplacement reste necessaire.
                      Relancez le Matching automatique.
                    </p>
                  )}
                </div>
              )}

              {detail.completed_reviews >= 2 && (
                <div className={`m3-pd-notice ${
                  hasDivergence ? 'warning' : 'neutral'
                }`}>
                  <strong>
                    {hasDivergence
                      ? 'Divergence scientifique detectee'
                      : detail.recommendations_complete
                        ? 'Recommandations concordantes'
                        : 'Recommandations incompletes'}
                  </strong>

                  {scoreGap !== null &&
                    Number.isFinite(scoreGap) && (
                      <p>
                        Ecart des scores :
                        {' '}{scoreGap.toFixed(2)} / 100
                      </p>
                    )}

                  {hasDivergence && (
                    <p>
                      Le president tranche sans solliciter
                      une troisieme evaluation.
                    </p>
                  )}
                </div>
              )}

              {assignments.some((a) => ['ASSIGNED', 'IN_PROGRESS'].includes(a.status)) && (
                <ReminderButton key={submissionId} submissionId={submissionId} />
              )}

              {assignments.length === 0 && (
                <div className="m3-card m3-empty">
                  Aucun reviewer attribué.
                </div>
              )}

              {assignments.map((assignment, index) => (
                <ReviewCard
                  key={assignment.id}
                  assignment={assignment}
                  index={index}
                />
              ))}
            </section>

            <section className="m3-card m3-pd-section">
              <h2>5. Décision scientifique finale</h2>

              {actionError && (
                <div className="m3-error" role="alert">
                  {actionError}
                </div>
              )}

              {decided && (
                <div
                  className={`m3-pd-notice ${
                    currentDecision?.color || 'neutral'
                  }`}
                >
                  <h3>
                    Décision : {detail.decision_label}
                    {detail.accepted_format &&
                      ` - ${FORMAT_LABELS[detail.accepted_format]
                        || detail.accepted_format}`}
                  </h3>

                  <p>
                    Décision rendue le{' '}
                    {formatDate(detail.decided_at)}
                  </p>

                  <p>
                    La décision est définitive et le
                    rapport anonyme est accessible
                    à l'auteur.
                  </p>
                </div>
              )}

              {!decided && !canDecide && (
                <div className="m3-pd-notice warning">
                  <strong>🔒 Décision indisponible</strong>

                  <p>
                    Toutes les évaluations requises
                    doivent être terminées avant
                    de rendre une décision.
                  </p>

                  <p>
                    Progression : {detail.completed_reviews}
                    {' / '}
                    {detail.required_reviews}
                  </p>
                </div>
              )}

              {!decided && (
                <div className="m3-pd-decision-options">
                  {DECISIONS.map(item => (
                    <button
                      type="button"
                      key={item.value}
                      disabled={!canDecide || busy}
                      aria-pressed={
                        selectedDecision === item.value
                      }
                      className={`m3-pd-decision-option ${
                        item.color
                      } ${
                        selectedDecision === item.value
                          ? 'selected'
                          : ''
                      }`}
                      onClick={() => {
                        setSelectedDecision(item.value)
                        setAcceptedFormat('')
                        setConfirmed(false)
                        setActionError('')
                      }}
                    >
                      <strong>{item.label}</strong>
                      <small>{item.description}</small>
                    </button>
                  ))}
                </div>
              )}

              {canDecide && selectedDecision && (
                <>
                  {selectedDecision === 'ACCEPTED' && (
                    <div className="m3-pd-notice neutral">
                      <h3>Format de presentation accepte *</h3>

                      <p>
                        Format souhaite par l'auteur :
                        {' '}
                        {FORMAT_LABELS[detail.preferred_format] || '-'}
                      </p>

                      <label htmlFor="accepted-format">
                        Format definitif
                      </label>

                      <select
                        id="accepted-format"
                        className="m3-input"
                        value={acceptedFormat}
                        disabled={busy}
                        required
                        onChange={event => {
                          setAcceptedFormat(event.target.value)
                          setConfirmed(false)
                        }}
                      >
                        <option value="">
                          Choisir le format
                        </option>
                        <option value="ORAL">
                          Presentation orale
                        </option>
                        <option value="POSTER">
                          Poster scientifique
                        </option>
                      </select>
                    </div>
                  )}
                  <div className="m3-pd-notice warning">
                    Cette action est définitive.
                    L'auteur recevra une notification
                    et pourra consulter son rapport
                    d'évaluation anonyme.
                  </div>

                  <label htmlFor="decision-reason">Motif de la décision *</label>
                  <textarea
                    id="decision-reason"
                    className="m3-input"
                    rows={3}
                    maxLength={1000}
                    value={reason}
                    disabled={busy}
                    onChange={event => setReason(event.target.value)}
                  />

                  <label className="m3-pd-confirm">
                    <input
                      type="checkbox"
                      checked={confirmed}
                      disabled={busy}
                      onChange={event =>
                        setConfirmed(event.target.checked)
                      }
                    />

                    Je confirme la décision scientifique
                    définitive de cette communication.
                  </label>

                  <button
                    type="button"
                    className="m3-btn m3-btn-primary"
                    disabled={
                      !confirmed ||
                      !reason.trim() ||
                      busy ||
                      (selectedDecision === 'ACCEPTED' && !acceptedFormat)
                    }
                    onClick={handleDecision}
                  >
                    {busy
                      ? 'Enregistrement...'
                      : 'Valider la décision définitive →'}
                  </button>
                </>
              )}
            </section>

            <div className="m3-pd-bottom-actions">
              <button
                type="button"
                className="m3-btn m3-btn-outline"
                disabled={busy}
                onClick={onBack}
              >
                ← Retour aux communications
              </button>

              <button
                type="button"
                className="m3-btn m3-btn-outline"
                disabled={busy}
                onClick={refresh}
              >
                ↻ Actualiser le dossier
              </button>
            </div>
          </>
        )}
      </main>

      <footer className="m3-president-footer">
        Chinguett · Dossier scientifique confidentiel
      </footer>
    </div>
  )
}
