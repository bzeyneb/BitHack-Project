import { useLocation } from 'react-router-dom'

const pageTitles = {
  '/': 'Portail scientifique',
  '/communications': 'Appels à communications',
  '/inscription': 'Inscription et paiement',
  '/verification': 'Vérification des attestations',
  '/auteur': 'Espace auteur',
  '/evaluateur': 'Espace évaluateur',
  '/comite': 'Comité scientifique',
  '/pointage': 'Pointage des participants',
}

export default function Header({
  onMenuToggle,
  isMenuOpen = false,
}) {
  const { pathname } = useLocation()

  const section = pathname.split('/')[1]
  const basePath = section ? `/${section}` : '/'

  const title =
    pageTitles[basePath] || 'Manifestations scientifiques'

  return (
    <header className="scientia-header">
      <div className="scientia-header-left">
        <button
          type="button"
          className="scientia-menu-button"
          onClick={onMenuToggle}
          aria-label={
            isMenuOpen
              ? 'Fermer le menu'
              : 'Ouvrir le menu'
          }
          aria-expanded={isMenuOpen}
        >
          <svg
            width="22"
            height="22"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
            aria-hidden="true"
          >
            {isMenuOpen ? (
              <path d="M6 6l12 12M18 6L6 18" />
            ) : (
              <path d="M3 6h18M3 12h18M3 18h18" />
            )}
          </svg>
        </button>

        <div className="scientia-header-heading">
          <p className="scientia-breadcrumb">
            Université / Manifestations scientifiques
          </p>

          <h1 className="scientia-page-title">
            {title}
          </h1>
        </div>
      </div>

      <div className="scientia-header-right">
        {import.meta.env.DEV ? (
          <span className="scientia-dev-indicator">
            <span aria-hidden="true" />
            Mode développement
          </span>
        ) : (
          <span className="scientia-portal-label">
            Portail universitaire
          </span>
        )}
      </div>
    </header>
  )
}