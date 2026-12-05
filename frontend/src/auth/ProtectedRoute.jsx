
import {
  Navigate,
  useLocation,
  Link,
} from 'react-router-dom'

import { useAuth } from './AuthContext'

export default function ProtectedRoute({
  children,
  allowedRoles = [],
  committeeRequired = false,
  reviewerRequired = false,
  presidentRequired = false,
}) {
  const {
    user,
    loading,
    hasRole,
    loggedOut,
  } = useAuth()

  const location = useLocation()

  // Vérification de la session

  if (loading) {
    return (
      <div className="m1-session-loading">
        <div className="m1-loading-spinner" />
        <h3>Chargement de votre espace...</h3>
        <p>Vérification de votre session.</p>
      </div>
    )
  }

  // Redirection vers la connexion

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={loggedOut ? undefined : { from: location }}
      />
    )
  }

  // Vérification des rôles globaux

  const roleDenied =
    allowedRoles.length > 0 &&
    !hasRole(...allowedRoles)

  // Accès à l'espace chercheur

  const committeeDenied =
    committeeRequired &&
    user.has_committee_access !== true

  // Accès à l'espace évaluateur

  const reviewerDenied =
    reviewerRequired &&
    user.is_reviewer !== true

  // Accès à l'espace président

  const presidentDenied =
    presidentRequired &&
    user.is_committee_president !== true

  const accessDenied =
    roleDenied ||
    committeeDenied ||
    reviewerDenied ||
    presidentDenied

  // Accès non autorisé

  if (accessDenied) {
    return (
      <section className="scientia-verification-card">

        <h2>403 — Accès non autorisé</h2>

        <p>
          Votre compte ne dispose pas des
          permissions nécessaires pour
          accéder à cet espace.
        </p>

        <Link
          to="/"
          className="scientia-primary-link"
        >
          Retour à l'accueil
        </Link>

      </section>
    )
  }

  // Accès autorisé

  return children
}
