import {
  useLocation,
  useNavigate,
} from 'react-router-dom'

import { useAuth } from '../../auth/AuthContext'

import {
  getAvailableWorkspaces,
  getActiveWorkspace,
} from '../../auth/workspaceConfig'

export default function WorkspaceSwitcher({
  onNavigate,
}) {
  const { user, loading } = useAuth()

  const { pathname } = useLocation()
  const navigate = useNavigate()

  if (loading || !user) return null

  const workspaces = getAvailableWorkspaces(user)

  const activeWorkspace = getActiveWorkspace(
    pathname,
    user
  )

  function handleChange(event) {
    const workspace = workspaces.find(
      (item) => item.id === event.target.value
    )

    if (!workspace) return

    navigate(workspace.home)
    onNavigate?.()
  }

  return (
    <div className="scientia-workspace-switcher">

      <label className="scientia-workspace-label">
        <span>Espace de travail</span>

        <select
          className="scientia-workspace-select"
          value={activeWorkspace.id}
          onChange={handleChange}
        >
          {workspaces.map((workspace) => (
            <option
              key={workspace.id}
              value={workspace.id}
            >
              {workspace.label}
            </option>
          ))}
        </select>

      </label>

    </div>
  )
}