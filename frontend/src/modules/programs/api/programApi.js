import { request } from '../../m3/api/m3Api'

const BASE = '/programs'

export const programApi = {

  listEvents(signal) {
    return request(`${BASE}/events/`, { signal })
  },

  listSessions(eventId, signal) {
    return request(
      `${BASE}/events/${eventId}/sessions/`,
      { signal }
    )
  },

  getSession(sessionId, signal) {
    return request(
      `${BASE}/sessions/${sessionId}/`,
      { signal }
    )
  },

  createSession(eventId, data) {
    return request(
      `${BASE}/events/${eventId}/sessions/`,
      {
        method: 'POST',
        body: data,
      }
    )
  },

  updateSession(sessionId, data) {
    return request(
      `${BASE}/sessions/${sessionId}/update/`,
      {
        method: 'PATCH',
        body: data,
      }
    )
  },

  listEligibleSubmissions(eventId, signal) {
    return request(
      `${BASE}/events/${eventId}/eligible-submissions/`,
      { signal }
    )
  },

  addCommunication(sessionId, data) {
    return request(
      `${BASE}/sessions/${sessionId}/communications/`,
      {
        method: 'POST',
        body: data,
      }
    )
  },

  listGuests(eventId, signal) {
    return request(
      `${BASE}/events/${eventId}/guests/`,
      { signal }
    )
  },

  createGuest(eventId, data) {
    return request(
      `${BASE}/events/${eventId}/guests/`,
      {
        method: 'POST',
        body: data,
      }
    )
  },

  getSettings(eventId, signal) {
    return request(
      `${BASE}/events/${eventId}/settings/`,
      { signal }
    )
  },

  updateSettings(eventId, data) {
    return request(
      `${BASE}/events/${eventId}/settings/`,
      {
        method: 'PATCH',
        body: data,
      }
    )
  },

  publishProgram(eventId) {
    return request(
      `${BASE}/events/${eventId}/publish/`,
      {
        method: 'POST',
        body: {},
      }
    )
  },

  getPublicProgram(slug, signal) {
    return request(
      `${BASE}/public/${encodeURIComponent(slug)}/`,
      { signal }
    )
  },
}

export function formatProgramError(error) {
  const details = error?.details

  if (details && typeof details === 'object') {
    const messages = Object.entries(details)
      .map(([field, value]) => {
        const message = Array.isArray(value)
          ? value.join(' ')
          : typeof value === 'object'
            ? JSON.stringify(value)
            : String(value)

        if (['detail', 'message', 'non_field_errors'].includes(field)) {
          return message
        }

        return `${field}: ${message}`
      })

    if (messages.length) {
      return messages.join('\n')
    }
  }

  return error?.message || 'Une erreur est survenue.'
}

export function toLocalInput(value) {
  if (!value) return ''

  const date = new Date(value)

  if (Number.isNaN(date.getTime())) return ''

  const local = new Date(
    date.getTime() - date.getTimezoneOffset() * 60000
  )

  return local.toISOString().slice(0, 16)
}

export function toApiDate(value) {
  return value ? new Date(value).toISOString() : null
}

export function formatDateTime(value) {
  if (!value) return '-'

  return new Intl.DateTimeFormat('fr-FR', {
    dateStyle: 'medium',
    timeStyle: 'short',
  }).format(new Date(value))
}

export function formatTime(value) {
  if (!value) return '-'

  return new Intl.DateTimeFormat('fr-FR', {
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value))
}

export const SESSION_TYPES = {
  ORAL: 'Communication orale',
  POSTER: 'Session posters',
  KEYNOTE: 'Conference invitee',
}

export const SESSION_MODES = {
  ONSITE: 'Presentiel',
  ONLINE: 'En ligne',
  HYBRID: 'Hybride',
}
