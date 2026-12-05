
/**
 * SCIENTIA R6
 * Central registry of available workspaces.
 *
 * Navigation configuration only.
 * Backend permissions remain authoritative.
 */

export const WORKSPACES = [
  {
    id: 'public',
    label: 'Portail public',
    icon: 'globe',
    home: '/',
    routes: [
      '/',
      '/manifestations',
      '/agenda',
      '/communications',
      '/inscription',
      '/verification',
      '/verifier-inscription',
      '/programme',
    ],
    canAccess: () => true,
  },

  {
    id: 'author',
    label: 'Espace Auteur',
    icon: 'graduation',
    home: '/auteur',
    routes: ['/auteur'],
    canAccess: (user) => Boolean(user),
  },

  {
    id: 'organizer',
    label: 'Espace Organisateur',
    icon: 'calendar',
    home: '/organisateur',
    routes: [
      '/organisateur',
      '/planning-scientifique',
      '/reglage-appel',
    ],
    canAccess: (user) =>
      hasAnyRole(user, ['A2', 'N1', 'N2', 'N3', 'N4']),
    getHome: (user) =>
      hasAnyRole(user, ['A2', 'N1', 'N2', 'N3', 'N4'])
        ? '/organisateur'
        : '/planning-scientifique',
  },

  {
    id: 'reviewer',
    label: 'Espace Evaluateur',
    icon: 'review',
    home: '/evaluateur',
    routes: ['/evaluateur'],
    canAccess: (user) =>
      user?.is_reviewer === true,
  },

  {
    id: 'president',
    label: 'Presidence scientifique',
    icon: 'users',
    home: '/comite',
    routes: ['/comite'],
    canAccess: (user) =>
      user?.is_committee_president === true,
  },

  {
    id: 'researcher',
    label: 'Comite et invitations',
    icon: 'users',
    home: '/chercheur',
    routes: ['/chercheur'],
    canAccess: (user) =>
      user?.has_committee_access === true,
  },

  {
    id: 'department',
    label: 'Validation N1',
    icon: 'building',
    home: '/validation-n1',
    routes: ['/validation-n1'],
    canAccess: (user) =>
      hasAnyRole(user, ['N1', 'N4']),
  },

  {
    id: 'faculty',
    label: 'Espace Faculte - N2',
    icon: 'building',
    home: '/validation-n2',
    routes: ['/validation-n2'],
    canAccess: (user) =>
      hasAnyRole(user, ['N2']),
  },

  {
    id: 'rectorate',
    label: 'Espace Rectorat - N3',
    icon: 'building',
    home: '/validation-n3',
    routes: ['/validation-n3'],
    canAccess: (user) =>
      hasAnyRole(user, ['N3']),
  },

  {
    id: 'personal',
    label: 'Services personnels',
    icon: 'users',
    home: '/notifications',
    routes: [
      '/notifications',
      '/attestations',
      '/comite-organisation',
    ],
    canAccess: (user) => Boolean(user),
  },

  {
    id: 'dashboards',
    label: 'Tableaux de bord',
    icon: 'building',
    home: '/tableaux-de-bord',
    routes: ['/tableaux-de-bord'],
    canAccess: (user) =>
      hasAnyRole(user, ['A2', 'N1', 'N2', 'N3', 'N4']),
  },

  {
    id: 'attendance',
    label: 'Espace Pointage',
    icon: 'scan',
    home: '/pointage',
    routes: ['/pointage'],
    canAccess: (user) =>
      hasAnyRole(user, ['A3']) || user?.is_volunteer === true,
  },
]

export function hasAnyRole(user, roles) {
  return roles.some(
    (role) => (user?.roles || []).includes(role)
  )
}

export function getAvailableWorkspaces(user) {
  return WORKSPACES
    .filter((workspace) =>
      workspace.canAccess(user)
    )
    .map((workspace) => ({
      ...workspace,
      home: workspace.getHome
        ? workspace.getHome(user)
        : workspace.home,
    }))
}

export function getActiveWorkspace(pathname, user) {
  const available = getAvailableWorkspaces(user)

  const active = available.find((workspace) =>
    workspace.routes.some((route) =>
      route === '/'
        ? pathname === '/'
        : pathname === route ||
          pathname.startsWith(`${route}/`)
    )
  )

  return active || available.find(
    (workspace) => workspace.id === 'public'
  )
}

export function getDefaultWorkspace(user) {
  const available = getAvailableWorkspaces(user)

  return available.find(
    (workspace) => workspace.id !== 'public'
  ) || available[0]
}
