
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
}) {
  const {
    user,
    loading,
    hasRole,
  } = useAuth()

  const location = useLocation()

  if (loading) {
    return (
      <div className="m1-session-loading">
        <div className="m1-loading-spinner" />
        <h3>Chargement de votre espace...</h3>
        <p>Vérification de votre session.</p>
      </div>
    )
  }

  if (!user) {
    return (
      <Navigate
        to="/login"
        replace
        state={{ from: location }}
      />
    )
  }

  const roleDenied =
    allowedRoles.length > 0 &&
    !hasRole(...allowedRoles)

  const committeeDenied =
    committeeRequired &&
    !user.has_committee_access

  if (roleDenied || committeeDenied) {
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

  return children
}
