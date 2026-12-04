import { Link } from 'react-router-dom'

const services = [
  {
    number: '01',
    title: 'Communications scientifiques',
    description:
      'Découvrez les appels à communications et soumettez vos travaux de recherche.',
    action: 'Découvrir les appels',
    to: '/communications',
    color: 'blue',
  },
  {
    number: '02',
    title: 'Participation aux événements',
    description:
      'Inscrivez-vous aux manifestations scientifiques et obtenez votre badge de participation.',
    action: "S'inscrire",
    to: '/inscription',
    color: 'green',
  },
  {
    number: '03',
    title: 'Authenticité des attestations',
    description:
      'Vérifiez en ligne la validité des attestations délivrées par la plateforme.',
    action: 'Vérifier une attestation',
    to: '/verification',
    color: 'gold',
  },
]

const workflow = [
  'Publication',
  'Soumission',
  'Évaluation',
  'Inscription',
  'Attestation',
]

export default function Home() {
  return (
    <div className="scientia-home">

      <section className="scientia-hero">
        <div className="scientia-hero-content">

          <span className="scientia-hero-eyebrow">
            Portail universitaire · Module R6
          </span>

          <h2>La science nous rassemble.</h2>

          <p>
            Découvrez les manifestations scientifiques,
            partagez vos recherches et participez à une
            communauté universitaire tournée vers
            l'innovation.
          </p>

          <div className="scientia-hero-actions">
            <Link
              to="/communications"
              className="scientia-primary-link"
            >
              Découvrir les appels
              <span aria-hidden="true"> →</span>
            </Link>

            <Link
              to="/verification"
              className="scientia-secondary-link"
            >
              Vérifier une attestation
            </Link>
          </div>
        </div>

        <svg
          className="scientia-hero-art"
          viewBox="0 0 300 300"
          fill="none"
          aria-hidden="true"
        >
          <circle
            cx="150"
            cy="150"
            r="120"
            stroke="#60a5fa"
            strokeOpacity=".2"
          />

          {[0, 60, 120].map((angle) => (
            <ellipse
              key={angle}
              cx="150"
              cy="150"
              rx="115"
              ry="45"
              transform={`rotate(${angle} 150 150)`}
              stroke="#93c5fd"
              strokeOpacity=".65"
              strokeWidth="1.5"
            />
          ))}

          <circle
            cx="150"
            cy="150"
            r="17"
            fill="#60a5fa"
          />

          <circle
            cx="265"
            cy="150"
            r="6"
            fill="#bfdbfe"
          />

          <circle
            cx="92"
            cy="50"
            r="5"
            fill="#bfdbfe"
          />
        </svg>
      </section>

      <section className="scientia-services">

        <div className="scientia-section-heading">
          <span>Services universitaires</span>
          <h2>Un portail, plusieurs possibilités</h2>
          <p>
            Retrouvez les services essentiels de votre
            parcours scientifique.
          </p>
        </div>

        <div className="scientia-service-grid">
          {services.map((service) => (
            <article
              key={service.number}
              className="scientia-service-card"
            >
              <div
                className={
                  `scientia-service-icon ${service.color}`
                }
              >
                {service.number}
              </div>

              <h3>{service.title}</h3>

              <p>{service.description}</p>

              <Link
                to={service.to}
                className="scientia-service-link"
              >
                {service.action}
                <span aria-hidden="true"> →</span>
              </Link>
            </article>
          ))}
        </div>
      </section>

      <section className="scientia-workflow">

        <div className="scientia-section-heading">
          <span>Cycle scientifique</span>
          <h2>De la publication à la reconnaissance</h2>
          <p>
            Un parcours intégré pour accompagner chaque
            manifestation scientifique.
          </p>
        </div>

        <ol className="scientia-workflow-steps">
          {workflow.map((step, index) => (
            <li key={step}>
              <span className="scientia-step-number">
                {index + 1}
              </span>
              <strong>{step}</strong>
            </li>
          ))}
        </ol>
      </section>

    </div>
  )
}