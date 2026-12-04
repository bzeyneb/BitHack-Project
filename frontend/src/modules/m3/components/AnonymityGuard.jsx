import '../../m3/styles/anonymity-guard.css'

const CHECKS = [
  'Comparaison des empreintes SHA-256',
  'Détection des noms des auteurs',
  'Détection des adresses e-mail',
  'Recherche des affiliations',
]

const RISK_CONFIG = {
  LOW: {
    icon: '✓',
    title: 'Aucun indice d’identité détecté',
    description:
      'Vous pouvez poursuivre votre soumission.',
  },

  MEDIUM: {
    icon: '!',
    title: 'Risque modéré détecté',
    description:
      'Vérifiez les éléments signalés avant de continuer.',
  },

  HIGH: {
    icon: '×',
    title: 'Risque d’identification détecté',
    description:
      'Corrigez votre document avant de poursuivre.',
  },
}

export default function AnonymityGuard({
  report = null,
  loading = false,
  error = '',
  disabled = false,
  onAnalyze,
}) {

  const risk = report?.risk_level

  const config = RISK_CONFIG[risk]

  const findings = report?.findings || []

  return (
    <section
      className="m3-anonymity-guard"
      aria-busy={loading}
    >

      <header className="m3-guard-header">

        <div
          className="m3-guard-icon"
          aria-hidden="true"
        >
          <svg
            width="28"
            height="28"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11" />
            <path d="m9 12 2 2 4-4" />
          </svg>
        </div>

        <div>
          <h3>Smart Anonymity Guard</h3>

          <p>
            Protection intelligente du Double Blind Review
          </p>
        </div>

      </header>

      <p className="m3-guard-description">
        Analysez votre version anonymisée avant
        de soumettre votre communication scientifique.
      </p>

      <div className="m3-guard-checks">

        {CHECKS.map(check => (
          <div
            className="m3-guard-check"
            key={check}
          >
            <span aria-hidden="true">◎</span>

            <span>{check}</span>
          </div>
        ))}

      </div>

      {loading && (
        <div
          className="m3-guard-loading"
          role="status"
        >
          <span
            className="m3-guard-spinner"
            aria-hidden="true"
          />

          Analyse sécurisée des documents en cours...
        </div>
      )}

      {error && (
        <div
          className="m3-guard-error"
          role="alert"
        >
          {error}
        </div>
      )}

      {!loading && config && (
        <div
          className={
            `m3-guard-result m3-guard-${risk.toLowerCase()}`
          }
          role={risk === 'HIGH' ? 'alert' : 'status'}
        >

          <div className="m3-guard-result-header">

            <span
              className="m3-guard-result-icon"
              aria-hidden="true"
            >
              {config.icon}
            </span>

            <div>
              <strong>{config.title}</strong>

              <p>{config.description}</p>
            </div>

          </div>

          {findings.length > 0 && (
            <ul className="m3-guard-findings">

              {findings.map((finding, index) => (
                <li key={`${finding.type}-${index}`}>

                  <span
                    className={
                      `m3-guard-severity ${
                        finding.severity.toLowerCase()
                      }`
                    }
                  >
                    {finding.severity === 'HIGH'
                      ? 'Élevé'
                      : 'Modéré'}
                  </span>

                  <span>{finding.message}</span>

                </li>
              ))}

            </ul>
          )}

        </div>
      )}

      <button
        type="button"
        className="m3-guard-button"
        onClick={onAnalyze}
        disabled={disabled || loading}
      >
        {loading
          ? 'Analyse en cours...'
          : report
            ? 'Relancer l’analyse'
            : 'Analyser l’anonymat'}
      </button>

      <p className="m3-guard-privacy">
        Analyse confidentielle, sans enregistrement
        permanent des documents à cette étape.
      </p>

      <p className="m3-guard-disclaimer">
        Les contrôles automatiques ne garantissent pas
        un anonymat absolu. Une nouvelle vérification
        sera effectuée lors de la soumission finale.
      </p>

    </section>
  )
}