import {
  NavLink,
  useNavigate,
  useLocation,
} from 'react-router-dom'

import { useAuth } from '../../auth/AuthContext'
import useUnreadCount from '../../modules/notifications/useUnreadCount'
import '../../modules/notifications/notifications.css'
import { getActiveWorkspace } from '../../auth/workspaceConfig'

const publicLinks = [
  {
    to: '/',
    label: 'Accueil',
    icon: 'home',
  },
  {
    to: '/manifestations',
    label: 'Manifestations',
    icon: 'calendar',
  },
  {
    to: '/agenda',
    label: 'Agenda',
    icon: 'calendar',
  },
  {
    to: '/communications',
    label: 'Appels à communications',
    icon: 'article',
  },
  {
    to: '/inscription',
    label: 'Inscription',
    icon: 'ticket',
  },
  {
    to: '/verification',
    label: 'Vérifier une attestation',
    icon: 'shield',
  },
]

const iconPaths = {
  home: 'M3 10 12 3l9 7v11H3z M9 21v-8h6v8',

  article: 'M5 3h14v18H5z M8 8h8 M8 12h8 M8 16h5',

  ticket: 'M3 5h18v14H3z M7 9h10 M7 13h6',

  shield: 'M12 2 3 6v6c0 5 9 10 9 10s9-5 9-10V6z M8 12l3 3 5-6',

  review: 'M5 3h14v18H5z M8 12l3 3 5-6',

  users: 'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8 M20 21v-2a4 4 0 0 0-3-4',

  scan: 'M3 8V3h5 M16 3h5v5 M21 16v5h-5 M8 21H3v-5 M3 12h18',

  graduation: 'M2 9 12 4l10 5-10 5z M6 11v6c4 3 8 3 12 0v-6',

  bell: 'M6 9a6 6 0 0 1 12 0v5l2 3H4l2-3z M10 20h4',

  calendar: 'M3 5h18v16H3z M7 3v4 M17 3v4 M3 10h18 M7 14h2 M12 14h2 M7 17h2',

  building: 'M3 21h18 M5 21V8l7-5 7 5v13 M9 21v-5h6v5 M9 10h1 M14 10h1',

  login: 'M10 17l5-5-5-5 M15 12H3 M15 3h6v18h-6',

  logout: 'M14 17l5-5-5-5 M19 12H7 M9 3H3v18h6',
}

function SidebarIcon({ name }) {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={iconPaths[name]} />
    </svg>
  )
}

function NavigationGroup({
  title,
  links,
  onNavigate,
}) {
  if (links.length === 0) return null

  return (
    <div className="scientia-nav-group">

      <p className="scientia-nav-title">
        {title}
      </p>

      {links.map((link) => (
        <NavLink
          key={link.to}
          to={link.to}
          end={link.to === '/'}
          onClick={onNavigate}
          className={({ isActive }) =>
            `scientia-nav-link${isActive ? ' is-active' : ''}`
          }
        >
          <SidebarIcon name={link.icon} />
          <span>{link.label}</span>
          {link.badge > 0 && (
            <span className="notif-badge" aria-label={`${link.badge} non lues`}>
              {link.badge}
            </span>
          )}
        </NavLink>
      ))}

    </div>
  )
}

export default function Sidebar({
  isOpen = false,
  onNavigate,
}) {
  const {
    user,
    loading,
    hasRole,
    handleLogout,
    loggingOut,
    error,
  } = useAuth()

  const navigate = useNavigate()
  const unread = useUnreadCount(user?.id)
  const { pathname } = useLocation()

  // Identification de l'espace actif depuis l'URL

  const activeWorkspace = getActiveWorkspace(
    pathname,
    user
  )

  // Liens disponibles selon les permissions

  const workspaceLinks = [
    {
      to: '/notifications',
      label: 'Notifications',
      icon: 'bell',
      badge: unread,
      allowed: Boolean(user),
    },
    {
      to: '/tableaux-de-bord',
      label: 'Tableaux de bord',
      icon: 'building',
      allowed: hasRole('A2', 'N1', 'N2', 'N3', 'N4'),
    },
    {
      to: '/comite-organisation',
      label: 'Comité d’organisation',
      icon: 'users',
      allowed: Boolean(user),
    },
    {
      to: '/attestations',
      label: 'Mes attestations',
      icon: 'shield',
      allowed: Boolean(user),
    },
    {
      to: '/auteur',
      label: 'Mes communications',
      icon: 'article',
      allowed: Boolean(user),
    },
    {
      to: '/organisateur',
      label: 'Mes manifestations',
      icon: 'calendar',
      allowed: hasRole('A2', 'N1', 'N2', 'N3', 'N4'),
    },
    {
      to: '/reglage-appel',
      label: 'Appel à communications',
      icon: 'article',
      allowed: hasRole('A2', 'N1', 'N4'),
    },
    {
      to: '/planning-scientifique',
      label: 'Planning scientifique',
      icon: 'calendar',
      allowed: hasRole('A2', 'N1', 'N4'),
    },
    {
      to: '/validation-n1',
      label: 'Validation N1',
      icon: 'building',
      allowed: hasRole('N1', 'N4'),
    },
    {
      to: '/validation-n2',
      label: 'Validation faculté',
      icon: 'building',
      allowed: hasRole('N2'),
    },
    {
      to: '/validation-n3',
      label: 'Validation rectorat',
      icon: 'building',
      allowed: hasRole('N3'),
    },
    {
      to: '/chercheur',
      label: 'Espace chercheur',
      icon: 'users',
      allowed: user?.has_committee_access === true,
    },
    {
      to: '/evaluateur',
      label: 'Espace évaluateur',
      icon: 'review',
      allowed: user?.is_reviewer === true,
    },
    {
      to: '/comite',
      label: 'Comité scientifique',
      icon: 'users',
      allowed: user?.is_committee_president === true,
    },
    {
      to: '/pointage',
      label: 'Pointage ATS',
      icon: 'scan',
      allowed: hasRole('A3') || user?.is_volunteer === true,
    },
  ].filter((link) => link.allowed)

  // Navigation contextuelle

  const sharedRoutes = [
    '/notifications',
    '/attestations',
    '/tableaux-de-bord',
  ]

  const activeLinks =
    activeWorkspace.id === 'public'
      ? publicLinks
      : workspaceLinks.filter((link) =>
          activeWorkspace.routes.includes(link.to) ||
          sharedRoutes.includes(link.to)
        )

  async function onLogout() {
    try {
      await handleLogout()
      onNavigate?.()
      navigate('/', { replace: true })
    } catch {
      // L'erreur est affichée via AuthProvider.
    }
  }

  return (
    <aside
      className={`scientia-sidebar${isOpen ? ' is-open' : ''}`}
    >
      <NavLink
        to="/"
        className="scientia-brand"
        onClick={onNavigate}
      >
        <div className="scientia-brand-icon">
          <SidebarIcon name="graduation" />
        </div>

        <div>
          <strong>Chinguett</strong>
          <small>Portail scientifique</small>
        </div>
      </NavLink>

      <nav
        className="scientia-navigation"
        aria-label="Navigation principale"
      >

        <NavigationGroup
          title={activeWorkspace.label}
          links={activeLinks}
          onNavigate={onNavigate}
        />

        {!loading &&
          user &&
          activeWorkspace.id !== 'public' && (
            <NavigationGroup
              title="Accès rapide"
              links={[
                {
                  to: '/',
                  label: 'Portail public',
                  icon: 'home',
                },
              ]}
              onNavigate={onNavigate}
            />
          )}

        {!loading && (
          <div className="scientia-nav-group">

            <p className="scientia-nav-title">
              Mon compte
            </p>

            {user ? (
              <button
                type="button"
                className="scientia-nav-link scientia-logout-button"
                onClick={onLogout}
                disabled={loggingOut}
              >
                <SidebarIcon name="logout" />

                <span>
                  {loggingOut
                    ? 'Déconnexion...'
                    : 'Déconnexion'}
                </span>
              </button>
            ) : (
              <>
              <NavLink
                to="/creer-compte"
                className="scientia-nav-link"
                onClick={onNavigate}
              >
                <SidebarIcon name="users" />
                <span>Créer un compte</span>
              </NavLink>
              <NavLink
                to="/login"
                className="scientia-nav-link"
                onClick={onNavigate}
              >
                <SidebarIcon name="login" />
                <span>Connexion</span>
              </NavLink>
              </>
            )}

            {error && user && (
              <p
                className="scientia-sidebar-error"
                role="alert"
              >
                {error}
              </p>
            )}

          </div>
        )}

      </nav>

      <div className="scientia-sidebar-footer">
        <span className="scientia-status-dot" />

        <div>
          <strong>BitHack 2.0</strong>
          <small>
            Manifestations scientifiques · R6
          </small>
        </div>
      </div>

    </aside>
  )
}
