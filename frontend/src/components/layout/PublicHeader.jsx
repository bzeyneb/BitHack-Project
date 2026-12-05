
import {
  Link,
  NavLink,
  useNavigate,
} from 'react-router-dom'

import {
  GraduationCap,
  LogIn,
  LogOut,
} from 'lucide-react'

import { useAuth } from '../../auth/AuthContext'
import WorkspaceSwitcher from './WorkspaceSwitcher'

const publicLinks = [
  { to: '/', label: 'Accueil' },
  { to: '/manifestations', label: 'Manifestations' },
  { to: '/agenda', label: 'Agenda' },
  { to: '/communications', label: 'Appels à communications' },
  { to: '/inscription', label: 'Inscription' },
  { to: '/verification', label: 'Vérification' },
]

export default function PublicHeader() {
  const navigate = useNavigate()

  const {
    user,
    loading,
    handleLogout,
    loggingOut,
    error,
  } = useAuth()

  async function onLogout() {
    try {
      await handleLogout()
      navigate('/', { replace: true })
    } catch {
      // L'erreur est gérée par AuthContext.
    }
  }

  return (
    <header className="scientia-public-header">

      <div className="scientia-public-top">

        <Link
          to="/"
          className="scientia-public-brand"
        >
          <span className="scientia-public-logo">
            <GraduationCap size={27} />
          </span>

          <span>
            <strong>Chinguett</strong>
            <small>
              Portail scientifique universitaire
            </small>
          </span>
        </Link>

        <div className="scientia-public-actions">

          {loading ? (
            <span role="status">
              Vérification de la session...
            </span>
          ) : user ? (
            <>
              <WorkspaceSwitcher />

              <span className="scientia-public-user">
                {user.full_name || user.username}
              </span>

              <button
                type="button"
                className="scientia-public-logout"
                onClick={onLogout}
                disabled={loggingOut}
              >
                <LogOut size={18} />
                {loggingOut
                  ? 'Déconnexion...'
                  : 'Déconnexion'}
              </button>
            </>
          ) : (
            <Link
              to="/login"
              className="scientia-header-login"
            >
              <LogIn size={18} />
              Connexion
            </Link>
          )}

        </div>

      </div>

      <nav
        className="scientia-public-nav"
        aria-label="Navigation publique"
      >
        {publicLinks.map((link) => (
          <NavLink
            key={link.to}
            to={link.to}
            end={link.to === '/'}
            className={({ isActive }) =>
              `scientia-public-link${isActive ? ' active' : ''}`
            }
          >
            {link.label}
          </NavLink>
        ))}
      </nav>

      {error && (
        <p
          className="scientia-public-error"
          role="alert"
        >
          {error}
        </p>
      )}

    </header>
  )
}
