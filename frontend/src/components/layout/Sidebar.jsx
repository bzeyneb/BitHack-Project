import { NavLink } from 'react-router-dom'

const publicLinks = [
  { to: '/', label: 'Accueil', icon: 'home' },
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

const workspaceLinks = [
  {
    to: '/auteur',
    label: 'Espace auteur',
    icon: 'article',
  },
  {
    to: '/evaluateur',
    label: 'Espace évaluateur',
    icon: 'review',
  },
  {
    to: '/comite',
    label: 'Comité scientifique',
    icon: 'users',
  },
  {
    to: '/pointage',
    label: 'Pointage ATS',
    icon: 'scan',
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

function NavigationGroup({ title, links, onNavigate }) {
  return (
    <div className="scientia-nav-group">
      <p className="scientia-nav-title">{title}</p>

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
        </NavLink>
      ))}
    </div>
  )
}

export default function Sidebar({
  isOpen = false,
  onNavigate,
}) {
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
          <strong>Scientia</strong>
          <small>Portail scientifique</small>
        </div>
      </NavLink>

      <nav
        className="scientia-navigation"
        aria-label="Navigation principale"
      >
        <NavigationGroup
          title="Espace public"
          links={publicLinks}
          onNavigate={onNavigate}
        />

        {import.meta.env.DEV && (
          <NavigationGroup
            title="Espaces de test"
            links={workspaceLinks}
            onNavigate={onNavigate}
          />
        )}
      </nav>

      <div className="scientia-sidebar-footer">
        <span className="scientia-status-dot" />
        <div>
          <strong>BitHack 2.0</strong>
          <small>Manifestations scientifiques · R6</small>
        </div>
      </div>
    </aside>
  )
}