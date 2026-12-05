
const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || '/api'
).replace(/\/+$/, '')

let authToken = null

export function setM3AuthToken(token) {
  authToken = token || null
}

// ==========================================
// API ERROR
// ==========================================

export class ApiError extends Error {
  constructor(message, status, details = null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.details = details
  }
}

// ==========================================
// CSRF PROTECTION
// ==========================================

function getCsrfToken() {
  const cookie = document.cookie
    .split('; ')
    .find(item => item.startsWith('csrftoken='))

  return cookie
    ? decodeURIComponent(cookie.slice('csrftoken='.length))
    : null
}

// ==========================================
// ERROR HANDLING
// ==========================================

function getErrorMessage(data, status) {
  if (typeof data === 'string' && data.trim()) {
    return data
  }

  if (data?.detail) {
    return String(data.detail)
  }

  if (data?.message) {
    return String(data.message)
  }

  if (data?.non_field_errors) {
    return String(data.non_field_errors)
  }

  if (status === 401 || status === 403) {
    return 'Authentification requise ou accès refusé.'
  }

  if (status === 404) {
    return 'Ressource introuvable.'
  }

  if (status === 400) {
    return 'Veuillez vérifier les données saisies.'
  }

  return `Erreur serveur (${status}).`
}

// ==========================================
// CENTRAL HTTP CLIENT
// ==========================================

export async function request(path, options = {}) {
  const {
    method = 'GET',
    body,
    responseType = 'json',
    signal,
  } = options

  const headers = new Headers()

  headers.set('Accept', 'application/json')

  if (authToken) {
    headers.set('Authorization', `Bearer ${authToken}`)
  }

  if (!['GET', 'HEAD', 'OPTIONS'].includes(method.toUpperCase())) {
    const csrfToken = getCsrfToken()

    if (csrfToken) {
      headers.set('X-CSRFToken', csrfToken)
    }
  }

  let requestBody = body

  if (body !== undefined && !(body instanceof FormData)) {
    headers.set('Content-Type', 'application/json')
    requestBody = JSON.stringify(body)
  }

  let response

  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: requestBody,
      credentials: 'include',
      signal,
    })
  } catch (error) {
    if (error.name === 'AbortError') {
      throw error
    }

    throw new ApiError(
      'Impossible de contacter le serveur.',
      0
    )
  }

  if (!response.ok) {
    let details = null

    const contentType =
      response.headers.get('Content-Type') || ''

    if (contentType.includes('application/json')) {
      details = await response.json().catch(() => null)
    }

    throw new ApiError(
      getErrorMessage(details, response.status),
      response.status,
      details
    )
  }

  if (response.status === 204) {
    return null
  }

  if (responseType === 'blob') {
    const contentType =
      response.headers.get('Content-Type') || ''

    if (!contentType.includes('application/pdf')) {
      throw new ApiError('Le fichier reçu est invalide.', 502)
    }

    return response.blob()
  }

  return response.json()
}

// ==========================================
// DOWNLOAD HELPER
// ==========================================

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')

  link.href = url
  link.download = filename

  document.body.appendChild(link)
  link.click()
  link.remove()

  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

// ==========================================
// QUERY PARAMETERS
// ==========================================

function buildQuery(params = {}) {
  const query = new URLSearchParams()

  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      query.set(key, String(value))
    }
  })

  const result = query.toString()

  return result ? `?${result}` : ''
}

// ==========================================
// PUBLIC CALL FOR PAPERS
// ==========================================

export const publicApi = {
  listCalls(signal) {
    return request('/call-for-papers/', { signal })
  },

  getCall(eventId, signal) {
    return request(`/call-for-papers/${eventId}/`, { signal })
  },
}

// ==========================================
// AUTHOR API
// ==========================================

export const authorApi = {

  checkAnonymity(data, signal) {
    const formData = new FormData()

    formData.append('event', String(data.event))
    formData.append('theme', String(data.theme))
    formData.append('title', data.title)
    formData.append('abstract', data.abstract)
    formData.append('keywords', data.keywords)
    formData.append('language', data.language || 'FR')
    formData.append('preferred_format', data.preferred_format || 'ORAL')

    formData.append(
      'authors',
      JSON.stringify(data.authors)
    )

    formData.append(
      'original_file',
      data.original_file
    )

    formData.append(
      'anonymous_file',
      data.anonymous_file
    )

    return request('/submissions/check-anonymity/', {
      method: 'POST',
      body: formData,
      signal,
    })
  },
  listInstitutions(signal) {
    return request('/submission-institutions/', {
      signal,
    })
  },

  listSubmissions(signal) {
    return request('/submissions/', { signal })
  },

  getSubmission(id, signal) {
    return request(`/submissions/${id}/`, { signal })
  },

  createSubmission(data) {
    const formData = new FormData()

    formData.append('event', data.event)
    formData.append('theme', data.theme)
    formData.append('title', data.title)
    formData.append('abstract', data.abstract)
    formData.append('keywords', data.keywords)
    formData.append('language', data.language || 'FR')
    formData.append('preferred_format', data.preferred_format || 'ORAL')
    formData.append('authors', JSON.stringify(data.authors))
    formData.append('original_file', data.original_file)
    formData.append('anonymous_file', data.anonymous_file)

    return request('/submissions/', {
      method: 'POST',
      body: formData,
    })
  },

  getReceipt(id) {
    return request(`/submissions/${id}/receipt/`)
  },

  async downloadReceipt(id, reference) {
    const blob = await request(
      `/submissions/${id}/receipt-pdf/`,
      { responseType: 'blob' }
    )

    downloadBlob(blob, `accuse-reception-${reference}.pdf`)
  },

  getReport(id) {
    return request(`/submissions/${id}/report/`)
  },

  submitRevision(id, data) {
    const formData = new FormData()

    formData.append('original_file', data.original_file)
    formData.append('anonymous_file', data.anonymous_file)
    formData.append('note', data.note)

    return request(`/submissions/${id}/revision/`, {
      method: 'POST',
      body: formData,
    })
  },
}

// ==========================================
// REVIEWER API
// ==========================================

export const reviewerApi = {
  listAssignments(signal) {
    return request('/reviewer/assignments/', { signal })
  },

  getAssignment(id) {
    return request(`/reviewer/assignments/${id}/`)
  },

  getCriteria(id) {
    return request(`/reviewer/assignments/${id}/criteria/`)
  },

  getReview(id) {
    return request(`/reviewer/assignments/${id}/review/`)
  },

  submitReview(id, data) {
    return request(`/reviewer/assignments/${id}/review/`, {
      method: 'POST',
      body: data,
    })
  },

  declareConflict(id, reason) {
    return request(`/reviewer/assignments/${id}/declare-conflict/`, {
      method: 'POST',
      body: { reason },
    })
  },

  getDownloadLink(id) {
    return request(`/reviewer/assignments/${id}/download-link/`)
  },

  async downloadAnonymousPaper(id) {
    const result = await reviewerApi.getDownloadLink(id)

    const parsed = new URL(
      result.download_url,
      window.location.origin
    )

    const token = parsed.searchParams.get('token')

    if (!token) {
      throw new ApiError('Lien de téléchargement invalide.', 400)
    }

    const blob = await request(
      `/reviewer/assignments/${id}/download/?token=${encodeURIComponent(token)}`,
      { responseType: 'blob' }
    )

    downloadBlob(blob, `anonymous-paper-${id}.pdf`)
  },
}

// ==========================================
// PRESIDENT API
// ==========================================

export const presidentApi = {
  listSubmissions(filters = {}, signal) {
    return request(
      `/committee/submissions/${buildQuery(filters)}`,
      { signal }
    )
  },

  getSubmission(id) {
    return request(`/committee/submissions/${id}/`)
  },

  getDashboard(eventId, signal) {
    return request(
      `/committee/submissions/dashboard/${buildQuery({
        event: eventId,
      })}`,
      { signal }
    )
  },

  remindReviewers(id) {
    return request(`/committee/submissions/${id}/remind/`, {
      method: 'POST',
    })
  },

  assignReviewers(id) {
    return request(`/committee/submissions/${id}/assign/`, {
      method: 'POST',
    })
  },

  decideSubmission(id, decision, acceptedFormat = null, reason = '') {
    const body = { decision, reason }

    if (decision === 'ACCEPTED' && acceptedFormat) {
      body.accepted_format = acceptedFormat
    }

    return request(`/committee/submissions/${id}/decide/`, {
      method: 'POST',
      body,
    })
  },
}
