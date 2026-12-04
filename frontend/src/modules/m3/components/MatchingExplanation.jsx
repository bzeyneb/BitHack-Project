import { useState } from 'react'
import '../../m3/styles/matching-explanation.css'

const RELEVANCE_LABELS = {
  HIGH: 'Forte correspondance',
  MEDIUM: 'Correspondance modérée',
  LOW: 'Faible correspondance',
  FALLBACK: 'Attribution de secours',
}

function formatScore(value) {
  if (value == null) return '—'

  const number = Number(value)

  return Number.isFinite(number)
    ? number.toLocaleString('fr-FR', {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })
    : '—'
}

function ScoreBar({ label, value, description, color }) {
  const number = Number(value)

  const valid =
    value != null &&
    Number.isFinite(number) &&
    number >= 0 &&
    number <= 100

  return (
    <div className="m3-match-metric">
      <div className="m3-match-metric-label">
        <span>{label}</span>
        <strong>{formatScore(value)} / 100</strong>
      </div>

      {valid && (
        <div
          className={`m3-match-track ${color}`}
          role="progressbar"
          aria-label={label}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={number}
        >
          <div style={{ width: `${number}%` }} />
        </div>
      )}

      <small>{description}</small>
    </div>
  )
}

function ScoreRing({ score, fallback }) {
  const number = Number(score)

  const valid =
    score != null &&
    Number.isFinite(number) &&
    number >= 0 &&
    number <= 100

  const radius = 44
  const circumference = 2 * Math.PI * radius

  const offset = valid
    ? circumference * (1 - number / 100)
    : circumference

  return (
    <div
      className={`m3-match-ring ${
        fallback ? 'fallback' : ''
      }`}
    >
      <svg
        viewBox="0 0 110 110"
        aria-hidden="true"
      >
        <circle
          className="m3-match-ring-track"
          cx="55"
          cy="55"
          r={radius}
        />

        <circle
          className="m3-match-ring-value"
          cx="55"
          cy="55"
          r={radius}
          strokeDasharray={circumference}
          strokeDashoffset={offset}
          transform="rotate(-90 55 55)"
        />
      </svg>

      <div className="m3-match-ring-content">
        <strong>{formatScore(score)}</strong>
        <small>Score / 100</small>
      </div>
    </div>
  )
}

export default function MatchingExplanation({
  explanation,
}) {
  const [expanded, setExpanded] = useState(false)

  if (!explanation) {
    return (
      <div className="m3-match-unavailable">
        <strong>Historique du matching indisponible</strong>

        <p>
          Aucun score historique exploitable n'est
          disponible pour cette affectation.
        </p>
      </div>
    )
  }

  const {
    algorithm,
    scientific_similarity,
    workload_at_assignment,
    workload_score,
    final_score,
    weights,
    relevance,
    relevance_label,
    fallback_used,
    recorded_at,
    historical,
  } = explanation

  const recordedDate = recorded_at
    ? new Date(recorded_at)
    : null

  const formattedDate =
    recordedDate &&
    !Number.isNaN(recordedDate.getTime())
      ? recordedDate.toLocaleString('fr-FR')
      : 'Non disponible'

  const similarityWeight = weights?.similarity
  const workloadWeight = weights?.workload

  return (
    <section className="m3-match-panel">

      <button
        type="button"
        className="m3-match-toggle"
        aria-expanded={expanded}
        onClick={() => setExpanded(value => !value)}
      >
        <span
          className="m3-match-icon"
          aria-hidden="true"
        >
          ✦
        </span>

        <span className="m3-match-heading">
          <strong>Smart Reviewer Matching</strong>

          <small>
            Comprendre cette attribution
          </small>
        </span>

        <span className="m3-match-mini-score">
          {formatScore(final_score)} / 100
        </span>

        <span
          className={`m3-match-chevron ${
            expanded ? 'expanded' : ''
          }`}
          aria-hidden="true"
        >
          ⌄
        </span>
      </button>

      {expanded && (
        <div className="m3-match-body">

          <div className="m3-match-summary">
            <div className="m3-match-summary-text">

              <span className="m3-match-eyebrow">
                EXPLICATION DE L'ATTRIBUTION
              </span>

              <h4>
                {RELEVANCE_LABELS[relevance] ||
                  relevance_label ||
                  'Correspondance non classée'}
              </h4>

              <p>{algorithm}</p>

              {historical && (
                <span className="m3-match-history">
                  Données historiques
                </span>
              )}
            </div>

            <ScoreRing
              score={final_score}
              fallback={fallback_used}
            />
          </div>

          <ScoreBar
            label="Similarité scientifique"
            value={scientific_similarity}
            description={
              `Correspondance textuelle · Poids ${
                similarityWeight ?? '—'
              } %`
            }
            color="purple"
          />

          <ScoreBar
            label="Score de charge"
            value={workload_score}
            description={
              `${
                workload_at_assignment ?? '—'
              } affectation(s) active(s) lors du matching · Poids ${
                workloadWeight ?? '—'
              } %`
            }
            color="blue"
          />

          <div className="m3-match-formula">
            <small>Calcul du score final</small>

            <strong>
              ({similarityWeight ?? '—'} % ×{' '}
              {formatScore(scientific_similarity)})
              {' + '}
              ({workloadWeight ?? '—'} % ×{' '}
              {formatScore(workload_score)})
              {' ≈ '}
              {formatScore(final_score)}
            </strong>
          </div>

          {fallback_used && (
            <div className="m3-match-fallback">
              <strong>
                ⚠ Attribution de secours
              </strong>

              <p>
                Aucune similarité textuelle détectée.
                Le système a sélectionné un évaluateur
                parmi les candidats éligibles selon
                le mécanisme de secours.
              </p>
            </div>
          )}

          <div className="m3-match-disclaimer">
            <strong>À propos de ce score</strong>

            <p>
              Ce score facilite la compréhension de
              l'attribution. Il ne représente ni une
              probabilité de réussite, ni une note
              scientifique de la communication.
            </p>
          </div>

          <footer className="m3-match-footer">
            <span>
              Historique enregistré le {formattedDate}
            </span>

            <span>
              Confidentiel · Président du comité
            </span>
          </footer>

        </div>
      )}
    </section>
  )
}