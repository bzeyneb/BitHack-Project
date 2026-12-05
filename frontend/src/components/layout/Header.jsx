
import {
  Link,
  useLocation,
} from 'react-router-dom'

import { useAuth } from '../../auth/AuthContext'
import WorkspaceSwitcher from './WorkspaceSwitcher'

const pageTitles = {
  '/': 'Portail scientifique',
  '/manifestations': 'Manifestations scientifiques',
  '/communications': 'Appels à communications',
  '/inscription': 'Inscription et paiement',
  '/verification': 'Vérification des attestations',
  '/auteur': 'Espace auteur',
  '/evaluateur': 'Espace évaluateur',
  '/comite': 'Comité scientifique',
  '/pointage': 'Pointage des participants',
  '/programme': 'Programme scientifique',
 '/planning-scientifique': 'Planning scientifique',
 '/organisateur': 'Espace organisateur',
 '/chercheur': 'Espace chercheur',
 '/validation-n2': 'Validation faculté',
 '/validation-n3': 'Validation rectorat',
}

const roleLabels = {
  A1: 'Étudiant',
  A2: 'Enseignant',
  A3: 'Personnel ATS',
  N1: 'Département',
  N2: 'Responsable faculté',
  N3: 'Responsable rectorat',
  N4: 'Directeur de laboratoire',
}

function getInitials(name) {
  return name
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join('') || 'U'
}

function getRoleLabel(user, pathname) {
  if (
    pathname === '/evaluateur' &&
    user.is_reviewer
  ) {
    return 'Évaluateur'
  }

  if (
    pathname === '/comite' &&
    user.is_committee_president
  ) {
    return 'Président du comité'
  }

  const labels = (user.roles || [])
    .map((role) => roleLabels[role] || role)

  if (user.is_reviewer) {
    labels.push('Évaluateur')
  }

  if (user.is_committee_president) {
    labels.push('Président du comité')
  }

  if (labels.length > 0) {
    return labels.join(' · ')
  }

  if (user.has_pending_invitations) {
    return 'Invitation en attente'
  }

  return user.is_external
    ? 'Chercheur externe'
    : 'Utilisateur'
}

export default function Header({
  onMenuToggle,
  isMenuOpen = false,
}) {
  const { pathname } = useLocation()

  const {
    user,
    loading,
  } = useAuth()

  const section = pathname.split('/')[1]

  const basePath = section
    ? `/${section}`
    : '/'

  const title =
    pageTitles[basePath] ||
    'Manifestations scientifiques'

  const displayName =
    user?.full_name?.trim() ||
    user?.username ||
    'Utilisateur'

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
        <WorkspaceSwitcher />
        {loading ? (
          <span
            className="scientia-portal-label"
            role="status"
          >
            Vérification de la session...
          </span>
        ) : user ? (

          <div className="scientia-user-profile">

            <div
              className="scientia-user-avatar"
              aria-hidden="true"
            >
              {getInitials(displayName)}
            </div>

            <div className="scientia-user-details">

              <strong title={displayName}>
                {displayName}
              </strong>

              <span
                className="scientia-user-role"
                title={getRoleLabel(user, pathname)}
              >
                {getRoleLabel(user, pathname)}
              </span>

              <span className="scientia-user-status">
                <span aria-hidden="true" />
                Connecté
              </span>

            </div>

          </div>

        ) : (

          <Link
            to="/login"
            className="scientia-header-login"
          >
            <svg
              width="18"
              height="18"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M10 17l5-5-5-5 M15 12H3 M15 3h6v18h-6" />
            </svg>

            Connexion
          </Link>

        )}

      </div>

    </header>
  )
}
