
import { useEffect, useRef, useState } from 'react'
import { reviewerApi } from '../../api/m3Api'
import '../../styles/m3.css'
import '../../styles/reviewer-dashboard.css'

const RECOMMENDATIONS = [
  { value: 'ACCEPT_ORAL', label: 'Acceptation orale' },
  { value: 'ACCEPT_POSTER', label: 'Acceptation poster' },
  { value: 'MINOR_REVISION', label: 'Revision mineure' },
  { value: 'REJECT', label: 'Refus' },
]

function formatDate(value) {
  if (!value) return '—'
  return new Date(value).toLocaleString('fr-FR')
}

export default function ReviewForm({
  assignment,
  onBack,
  onSuccess,
}) {
  const assignmentId = assignment.id
  const paper = assignment.submission
  const completed = assignment.status === 'COMPLETED'

  const [config, setConfig] = useState(null)
  const [scores, setScores] = useState({})
  const [authorComment, setAuthorComment] = useState('')
  const [confidentialComment, setConfidentialComment] = useState('')
  const [recommendation, setRecommendation] = useState('')
  const [conflictOpen, setConflictOpen] = useState(false)
  const [conflictReason, setConflictReason] = useState('')
  const [conflictResult, setConflictResult] = useState(null)
  const [confirmed, setConfirmed] = useState(false)
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [downloading, setDownloading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState(null)
  const [retry, setRetry] = useState(0)

  const submitLock = useRef(false)

  useEffect(() => {
    let active = true

    async function loadData() {
      try {
        const data = await reviewerApi.getCriteria(
          assignmentId
        )

        const existingReview = completed
          ? await reviewerApi.getReview(assignmentId)
          : null

        if (!active) return

        setConfig(data)

        if (existingReview) {
          setResult(existingReview)
          setRecommendation(existingReview.recommendation || '')
          setScores(existingReview.scores || {})
          setAuthorComment(
            existingReview.author_comment || ''
          )
          setConfidentialComment(
            existingReview.confidential_comment || ''
          )
        } else {
          setScores(
            Object.fromEntries(
              (data.criteria || []).map(
                criterion => [criterion.name, '']
              )
            )
          )
        }
      } catch (err) {
        if (active) {
          setError(err.message)
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    loadData()

    return () => {
      active = false
    }
  }, [assignmentId, completed, retry])

  const criteria = config?.criteria || []

  const readOnly = completed || Boolean(result)

  const totalWeight = criteria.reduce(
    (sum, criterion) =>
      sum + Number(criterion.weight),
    0
  )

  const validScores =
    criteria.length > 0 &&
    criteria.every(criterion => {
      const value = scores[criterion.name]

      return (
        value !== '' &&
        value != null &&
        Number.isFinite(Number(value)) &&
        Number(value) >= 0 &&
        Number(value) <= 100
      )
    })

  const weightedScore =
    validScores && totalWeight > 0
      ? criteria.reduce(
          (sum, criterion) =>
            sum +
            Number(scores[criterion.name]) *
            Number(criterion.weight),
          0
        ) / totalWeight
      : null

  const filledCriteria = criteria.filter(
    criterion =>
      scores[criterion.name] !== '' &&
      scores[criterion.name] != null
  ).length

  const canSubmit =
    config?.can_submit === true &&
    !readOnly &&
    !conflictOpen

  function updateScore(name, value) {
    setScores(previous => ({
      ...previous,
      [name]: value,
    }))

    setConfirmed(false)
    setError('')
  }

  function reload() {
    setLoading(true)
    setError('')
    setRetry(value => value + 1)
  }

  async function downloadPaper() {
    setDownloading(true)
    setError('')

    try {
      await reviewerApi.downloadAnonymousPaper(
        assignmentId
      )
    } catch (err) {
      setError(err.message)
    } finally {
      setDownloading(false)
    }
  }

  async function handleConflict() {
    if (submitLock.current || readOnly || conflictResult) return

    const reason = conflictReason.trim()

    if (!reason || reason.length > 2000) {
      setError('Indiquez un motif valide de 1 a 2000 caracteres.')
      return
    }

    submitLock.current = true
    setSubmitting(true)
    setError('')

    try {
      const response = await reviewerApi.declareConflict(
        assignmentId,
        reason
      )

      setConflictResult(response)
      setConflictOpen(false)
      setConfirmed(false)
    } catch (err) {
      setError(err.message)
    } finally {
      submitLock.current = false
      setSubmitting(false)
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()

    if (submitLock.current || readOnly) return

    setError('')

    if (!canSubmit) {
      setError(
        "La soumission de l'évaluation n'est pas autorisée."
      )
      return
    }

    if (!validScores || totalWeight <= 0) {
      setError(
        'Attribuez une note valide à chaque critère.'
      )
      return
    }

    if (!authorComment.trim()) {
      setError(
        "Le commentaire destiné à l'auteur est obligatoire."
      )
      return
    }

    if (
      authorComment.length > 5000 ||
      confidentialComment.length > 5000
    ) {
      setError(
        'Chaque commentaire est limité à 5000 caractères.'
      )
      return
    }

    if (!RECOMMENDATIONS.some(item => item.value === recommendation)) {
      setError('Choisissez une recommandation scientifique.')
      return
    }

    if (!confirmed) {
      setError(
        'Veuillez confirmer votre évaluation définitive.'
      )
      return
    }

    submitLock.current = true
    setSubmitting(true)

    try {
      const response = await reviewerApi.submitReview(
        assignmentId,
        {
          scores: Object.fromEntries(
            criteria.map(criterion => [
              criterion.name,
              Number(scores[criterion.name]),
            ])
          ),
          recommendation,
          author_comment: authorComment.trim(),
          confidential_comment:
            confidentialComment.trim(),
        }
      )

      setResult(response.review)
    } catch (err) {
      const details = err.details

      if (
        details &&
        typeof details === 'object' &&
        !Array.isArray(details)
      ) {
        setError(
          Object.entries(details)
            .map(([key, value]) =>
              `${key}: ${
                typeof value === 'string'
                  ? value
                  : JSON.stringify(value)
              }`
            )
            .join(' | ')
        )
      } else {
        setError(err.message)
      }
    } finally {
      submitLock.current = false
      setSubmitting(false)
    }
  }

  const displayedScore =
    result?.global_score ?? weightedScore

  if (conflictResult) {
    return (
      <div className="m3-app m3-reviewer">
        <main className="m3-container m3-reviewer-main">
          <section className="m3-card m3-review-section" role="status">
            <h2>Conflit d'interet enregistre</h2>

            <p>
              Votre affectation a ete retiree.
              Vous ne pouvez plus acceder a cette communication.
            </p>

            <div className="m3-review-notice">
              {conflictResult.replacement_success
                ? 'Un nouvel evaluateur a ete affecte automatiquement.'
                : 'Le comite scientifique doit organiser le remplacement.'}
            </div>

            <button
              type="button"
              className="m3-btn m3-btn-primary"
              onClick={onSuccess || onBack}
            >
              Retour a mes evaluations
            </button>
          </section>
        </main>
      </div>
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
              <small>Évaluation scientifique</small>
            </div>
          </div>

          <button
            type="button"
            className="m3-btn m3-btn-outline"
            disabled={submitting}
            onClick={onBack}
          >
            ← Mes évaluations
          </button>
        </div>
      </header>

      <main className="m3-container m3-reviewer-main">
        <section className="m3-reviewer-hero">
          <div>
            <span className="m3-reviewer-eyebrow">
              DOUBLE-BLIND PEER REVIEW
            </span>

            <h1>
              {readOnly
                ? 'Mon évaluation scientifique'
                : 'Évaluer une communication'}
            </h1>

            <p>
              Analysez la qualité scientifique de
              l'article selon les critères du comité.
            </p>
          </div>

          <div className="m3-reviewer-progress">
            <span>Score global pondéré</span>

            <strong>
              {displayedScore == null
                ? '—'
                : Number(displayedScore).toFixed(2)}
              {' '}/ 100
            </strong>

            <div className="m3-reviewer-progress-track">
              <div
                style={{
                  width: `${
                    displayedScore == null
                      ? 0
                      : Math.min(
                          100,
                          Math.max(0, Number(displayedScore))
                        )
                  }%`,
                }}
              />
            </div>

            <small>
              {readOnly
                ? 'Score enregistré par le serveur'
                : `${filledCriteria} / ${criteria.length} critères renseignés`}
            </small>
          </div>
        </section>

        <section className="m3-card m3-review-form-paper">
          <span className="m3-reviewer-theme">
            {paper.theme_name}
          </span>

          <h2>{paper.title}</h2>

          <p className="m3-muted">
            {assignment.event_title}
          </p>

          <div className="m3-reviewer-meta">
            <div>
              <small>Date limite</small>
              <strong>
                {formatDate(assignment.deadline)}
              </strong>
            </div>

            <div>
              <small>Version</small>
              <strong>V{paper.version}</strong>
            </div>

            <div>
              <small>Mode d'évaluation</small>
              <strong>Double aveugle</strong>
            </div>
          </div>

          <h4>Résumé scientifique</h4>

          <p className="m3-review-abstract">
            {paper.abstract}
          </p>

          <div className="m3-reviewer-keywords">
            {(paper.keywords || '')
              .split(',')
              .filter(value => value.trim())
              .map((value, index) => (
                <span key={index}>
                  {value.trim()}
                </span>
              ))}
          </div>

          <button
            type="button"
            className="m3-btn m3-btn-outline"
            disabled={downloading}
            onClick={downloadPaper}
          >
            {downloading
              ? 'Téléchargement...'
              : '↓ Télécharger le PDF anonyme'}
          </button>
        </section>

        {!readOnly && !loading && config && (
          <section className="m3-card m3-review-section">
            <h2>Conflit d'interet</h2>

            <p className="m3-muted">
              Signalez toute situation pouvant compromettre
              votre independance scientifique.
            </p>

            {!conflictOpen ? (
              <button
                type="button"
                className="m3-btn m3-btn-outline"
                disabled={submitting || downloading}
                onClick={() => {
                  setConflictOpen(true)
                  setConfirmed(false)
                  setError('')
                }}
              >
                Declarer un conflit d'interet
              </button>
            ) : (
              <>
                <label htmlFor="conflict-reason">
                  Motif confidentiel *
                </label>

                <textarea
                  id="conflict-reason"
                  className="m3-input"
                  rows={4}
                  maxLength={2000}
                  value={conflictReason}
                  disabled={submitting}
                  onChange={event =>
                    setConflictReason(event.target.value)
                  }
                  placeholder="Expliquez la nature du conflit..."
                />

                <small className="m3-review-counter">
                  {conflictReason.length} / 2000
                </small>

                <div className="m3-review-notice">
                  Cette action retire definitivement votre
                  affectation et declenche une tentative
                  de remplacement automatique.
                </div>

                <div className="m3-review-form-actions">
                  <button
                    type="button"
                    className="m3-btn m3-btn-outline"
                    disabled={submitting}
                    onClick={() => {
                      setConflictOpen(false)
                      setConflictReason('')
                      setError('')
                    }}
                  >
                    Annuler
                  </button>

                  <button
                    type="button"
                    className="m3-btn m3-btn-primary"
                    disabled={submitting || !conflictReason.trim()}
                    onClick={handleConflict}
                  >
                    {submitting
                      ? 'Enregistrement...'
                      : 'Confirmer le conflit'}
                  </button>
                </div>
              </>
            )}
          </section>
        )}

        {error && (
          <div
            className="m3-error m3-review-form-message"
            role="alert"
          >
            {error}

            {!config && !loading && (
              <button
                type="button"
                className="m3-btn m3-btn-outline"
                onClick={reload}
              >
                Réessayer
              </button>
            )}
          </div>
        )}

        {loading && (
          <div className="m3-empty" role="status">
            <div className="m3-spinner" />
            Chargement des critères...
          </div>
        )}

        {result && (
          <section
            className="m3-review-success"
            role="status"
          >
            <h3>✓ Évaluation enregistrée</h3>

            <p>
              Votre évaluation est définitive et
              accessible au comité scientifique.
            </p>

            <strong>
              Score officiel : {result.global_score} / 100
            </strong>

            <button
              type="button"
              className="m3-btn m3-btn-primary"
              onClick={onSuccess || onBack}
            >
              Retour à mes évaluations →
            </button>
          </section>
        )}

        {!loading && config && (
          <form
            className="m3-review-form"
            onSubmit={handleSubmit}
          >
            {!readOnly && !canSubmit && (
              <div className="m3-review-notice">
                La période d'évaluation est fermée
                ou la soumission n'est pas autorisée.
              </div>
            )}

            <section className="m3-card m3-review-section">
              <div>
                <h2>1. Critères scientifiques</h2>

                <p className="m3-muted">
                  Attribuez une note de 0 à 100
                  pour chaque critère.
                </p>
              </div>

              {criteria.length === 0 && (
                <div className="m3-error">
                  Aucun critère d'évaluation configuré.
                </div>
              )}

              {criteria.map((criterion, index) => {
                const value =
                  scores[criterion.name] ?? ''

                const contribution =
                  value !== '' &&
                  Number.isFinite(Number(value)) &&
                  totalWeight > 0
                    ? Number(value) *
                      Number(criterion.weight) /
                      totalWeight
                    : null

                return (
                  <div
                    className="m3-review-criterion"
                    key={criterion.name}
                  >
                    <div className="m3-review-criterion-header">
                      <div>
                        <label htmlFor={`score-${index}`}>
                          {index + 1}. {criterion.name}
                        </label>

                        <small>
                          Poids : {criterion.weight}
                        </small>
                      </div>

                      <div className="m3-review-score-input">
                        <input
                          id={`score-${index}`}
                          type="number"
                          className="m3-input"
                          min="0"
                          max="100"
                          step="0.01"
                          value={value}
                          placeholder="—"
                          required
                          disabled={
                            readOnly ||
                            submitting ||
                            !canSubmit
                          }
                          onChange={event =>
                            updateScore(
                              criterion.name,
                              event.target.value
                            )
                          }
                        />

                        <span>/ 100</span>
                      </div>
                    </div>

                    <input
                      type="range"
                      min="0"
                      max="100"
                      step="1"
                      aria-label={
                        `Note : ${criterion.name}`
                      }
                      value={
                        value === ''
                          ? 0
                          : Math.min(
                              100,
                              Math.max(0, Number(value))
                            )
                      }
                      disabled={
                        readOnly ||
                        submitting ||
                        !canSubmit
                      }
                      onChange={event =>
                        updateScore(
                          criterion.name,
                          event.target.value
                        )
                      }
                    />

                    <div className="m3-review-contribution">
                      <span>
                        Contribution au score global
                      </span>

                      <strong>
                        {contribution == null
                          ? '—'
                          : contribution.toFixed(2)}
                        {' '}pts
                      </strong>
                    </div>
                  </div>
                )
              })}

              <div className="m3-review-total">
                <span>Score global pondéré</span>

                <strong>
                  {displayedScore == null
                    ? '—'
                    : Number(displayedScore).toFixed(2)}
                  {' '}/ 100
                </strong>
              </div>
            </section>

            <section className="m3-card m3-review-section">
              <h2>2. Commentaires pour l'auteur</h2>

              <p className="m3-muted">
                Présentez les points forts, les
                faiblesses et les améliorations proposées.
              </p>

              <label htmlFor="author-comment">
                Commentaire scientifique *
              </label>

              <textarea
                id="author-comment"
                className="m3-input"
                rows={7}
                maxLength={5000}
                required
                disabled={
                  readOnly || submitting || !canSubmit
                }
                value={authorComment}
                placeholder="Points forts, limites et recommandations..."
                onChange={event => {
                  setAuthorComment(event.target.value)
                  setConfirmed(false)
                }}
              />

              <small className="m3-review-counter">
                {authorComment.length} / 5000
              </small>

              <div className="m3-review-notice">
                Ce commentaire sera transmis à l'auteur
                dans son rapport anonyme après la décision.
                N'y indiquez pas votre identité.
              </div>
            </section>

            <section className="m3-card m3-review-section">
              <h2>3. Commentaires confidentiels</h2>

              <p className="m3-muted">
                Informations réservées au comité
                scientifique.
              </p>

              <label htmlFor="confidential-comment">
                Commentaire confidentiel (facultatif)
              </label>

              <textarea
                id="confidential-comment"
                className="m3-input"
                rows={5}
                maxLength={5000}
                disabled={
                  readOnly || submitting || !canSubmit
                }
                value={confidentialComment}
                placeholder="Observations destinées au comité..."
                onChange={event => {
                  setConfidentialComment(event.target.value)
                  setConfirmed(false)
                }}
              />

              <small className="m3-review-counter">
                {confidentialComment.length} / 5000
              </small>

              <div className="m3-review-private">
                🔒 Ce commentaire ne sera pas
                communiqué à l'auteur.
              </div>
            </section>

            <section className="m3-card m3-review-section">
              <h2>4. Recommandation scientifique</h2>

              <p className="m3-muted">
                Proposez une orientation scientifique.
                La decision finale appartient au president du comite.
              </p>

              <label htmlFor="scientific-recommendation">
                Recommandation *
              </label>

              <select
                id="scientific-recommendation"
                className="m3-input"
                value={recommendation}
                required
                disabled={readOnly || submitting || !canSubmit}
                onChange={event => {
                  setRecommendation(event.target.value)
                  setConfirmed(false)
                }}
              >
                <option value="">
                  {readOnly
                    ? 'Non renseignee'
                    : 'Choisir une recommandation'}
                </option>

                {RECOMMENDATIONS.map(item => (
                  <option key={item.value} value={item.value}>
                    {item.label}
                  </option>
                ))}
              </select>

              <div className="m3-review-notice">
                Le score global est une aide a la decision.
                Il ne determine pas automatiquement
                votre recommandation.
              </div>
            </section>

            {!readOnly && (
              <section className="m3-card m3-review-section">
                <h2>5. Confirmation définitive</h2>

                <div className="m3-review-notice">
                  Après validation, votre évaluation
                  ne pourra plus être modifiée.
                </div>

                <label className="m3-review-confirm">
                  <input
                    type="checkbox"
                    checked={confirmed}
                    disabled={submitting || !canSubmit}
                    onChange={event =>
                      setConfirmed(event.target.checked)
                    }
                  />

                  <span>
                    Je confirme avoir évalué cette
                    communication de manière objective
                    et indépendante, et je valide
                    définitivement mes notes et commentaires.
                  </span>
                </label>

                <div className="m3-review-form-actions">
                  <button
                    type="button"
                    className="m3-btn m3-btn-outline"
                    disabled={submitting}
                    onClick={onBack}
                  >
                    Annuler
                  </button>

                  <button
                    type="submit"
                    className="m3-btn m3-btn-primary"
                    disabled={
                      submitting ||
                      !confirmed ||
                      !validScores ||
                      !authorComment.trim() ||
                      !recommendation ||
                      !canSubmit ||
                      totalWeight <= 0
                    }
                  >
                    {submitting
                      ? 'Enregistrement...'
                      : "Valider définitivement l'évaluation →"}
                  </button>
                </div>
              </section>
            )}
          </form>
        )}
      </main>

      <footer className="m3-reviewer-footer">
        UniScience · Évaluation scientifique confidentielle
      </footer>
    </div>
  )
}
