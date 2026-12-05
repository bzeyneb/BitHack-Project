const BASE = `${import.meta.env.VITE_API_BASE_URL || '/api'}/notifications/`

export const CHANGED_EVENT = 'notifications-changed'

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : ''
}

async function call(url, options = {}) {
  const response = await fetch(url, { credentials: 'include', ...options })

  if (!response.ok) {
    throw new Error(`Notifications indisponibles (HTTP ${response.status}).`)
  }

  return response.json()
}

async function post(url) {
  const data = await call(url, {
    method: 'POST',
    headers: { 'X-CSRFToken': csrfToken() },
  })
  window.dispatchEvent(new Event(CHANGED_EVENT))
  return data
}

export const getNotifications = () => call(BASE)
export const markRead = (id) => post(`${BASE}${id}/read/`)
export const markAllRead = () => post(`${BASE}read-all/`)
