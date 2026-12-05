
const API_URL = "/api/m1/events/";

// ==========================================
// 1. RECUPERER LE TOKEN CSRF
// ==========================================

function getCSRFToken() {

  const cookie = document.cookie
    .split("; ")
    .find(row => row.startsWith("csrftoken="));

  return cookie
    ? decodeURIComponent(cookie.split("=")[1])
    : "";
}

// ==========================================
// 2. COMMUNICATION AVEC DJANGO
// ==========================================

async function request(url, method = "GET", data = null) {

  const response = await fetch(url, {

    method: method,

    credentials: "include",

    headers: {
  "Content-Type": "application/json",
  "Accept": "application/json",
  "X-CSRFToken": getCSRFToken(),
},

    ...(data !== null && {
      body: JSON.stringify(data),
    }),

  });

  const content = await response.text();

  let result;

  try {

    result = content ? JSON.parse(content) : null;

  } catch {

    throw new Error(
      `Réponse Django invalide (HTTP ${response.status}).`
    );
  }

  if (!response.ok) {

    throw new Error(
      `Erreur ${response.status} : ${JSON.stringify(result)}`
    );
  }

  return result;
}

// ==========================================
// 3. RECUPERER LES MANIFESTATIONS
// ==========================================

export async function getEvents() {

  const data = await request(API_URL);

  if (Array.isArray(data)) {
    return data;
  }

  if (Array.isArray(data?.results)) {
    return data.results;
  }

  throw new Error("Format de réponse API invalide.");
}

// ==========================================
// 4. RECUPERER UNE MANIFESTATION
// ==========================================

export function getEvent(id) {

  return request(`${API_URL}${id}/`);
}

// ==========================================
// 5. CREER UNE MANIFESTATION
// ==========================================

export function createEvent(data) {

  return request(API_URL, "POST", data);
}

// ==========================================
// 6. MODIFIER UNE MANIFESTATION
// ==========================================

export function updateEvent(id, data) {

  return request(`${API_URL}${id}/`, "PATCH", data);
}

// ==========================================
// 7. SOUMETTRE UNE MANIFESTATION A N2
// ==========================================

export function submitEvent(id) {

  return request(
    `${API_URL}${id}/submit/`,
    "POST",
    {}
  );
}

// ==========================================
// DOCUMENTS (envoi multipart)
// ==========================================

export async function uploadDocuments(eventId, files) {
  for (const file of files) {
    const body = new FormData();
    body.append("file", file);

    const response = await fetch(`${API_URL}${eventId}/documents/`, {
      method: "POST",
      credentials: "include",
      headers: { "X-CSRFToken": getCSRFToken() },
      body,
    });

    if (!response.ok) {
      const result = await response.json().catch(() => ({}));
      const detail = Object.values(result).flat().join(" ");
      throw new Error(`${file.name} : ${detail || `envoi refusé (${response.status})`}`);
    }
  }
}

// ==========================================
// 8. CONVERTIR LES DONNEES DJANGO VERS REACT
// ==========================================

export function formatEvent(event) {

  const statuses = {

    DRAFT: "Brouillon",

    PENDING_N1: "En attente N1",

    PENDING_N2: "En attente N2",

    PENDING_N3: "En attente N3",

    PUBLISHED: "Validé",

    COMPLETED: "Terminé",

    CANCELLED: "Annulé",

  };

  const lastValidation = event.validations?.[0];

  let eventStatus =
    statuses[event.status] || event.status || "Inconnu";

  // Gestion des refus N2 et N3

  if (
    event.status === "DRAFT" &&
    lastValidation?.decision === "REJECTED"
  ) {

    eventStatus = `Refusé ${lastValidation.level}`;
  }

  return {

    id: event.id,

    title: event.title || "",

    type: event.event_type_label || event.event_type,

    eventType: event.event_type,

    organizer: event.organizer_name || "",

    institution: event.institution_name || "",

    location: event.location || "",

    startDate: event.start_date?.slice(0, 10) || "",

    endDate: event.end_date?.slice(0, 10) || "",

    objectives: event.objectives || "",

    description: event.description || "",

    budget: Number(event.estimated_budget || 0),

    format: event.format || "ONSITE",

    budgetLines: event.budget_lines || [],

    room: event.room || "",

    approvedBudget: event.approved_budget == null
      ? null
      : Number(event.approved_budget),

    budgetCode: event.budget_code || "",

    status: eventStatus,

    reason: eventStatus.startsWith("Refusé")
      ? lastValidation?.comment || ""
      : "",

    documents: event.documents || [],

    validations: event.validations || [],

    createdAt: event.created_at,

    updatedAt: event.updated_at,

    publishedAt: event.published_at,

  };
}

// ==========================================
// 9. CONVERTIR LES DONNEES REACT VERS DJANGO
// ==========================================

export function prepareEventData(event) {

  // Types de manifestations

  const eventTypes = {

    "Conférence": "CONFERENCE",

    "Conférence nationale": "NATIONAL_CONFERENCE",

    "Conférence internationale": "INTL_CONFERENCE",

    "Colloque international": "INTL_COLLOQUIUM",

    "Colloque national": "NAT_COLLOQUIUM",

    "École thématique internationale": "INTL_SCHOOL",

    "École thématique nationale": "NATIONAL_SCHOOL",

    "Journée doctorale": "DOCTORAL_DAY",

    "Table ronde / conférence-débat": "ROUND_TABLE",

    "Colloque": "COLLOQUIUM",

    "Séminaire": "SEMINAR",

    "Workshop": "WORKSHOP",

    "Atelier": "WORKSHOP",

    "Congrès": "CONGRESS",

    "Journée d'étude": "STUDY_DAY",

    "Journée d’études": "STUDY_DAY",

    "Journée d’étude": "STUDY_DAY",

    "Journée d'études": "STUDY_DAY",

    "Autre": "OTHER",

  };

  const eventType =
    eventTypes[event.type] || event.type;

  // Verification du type

  if (!Object.values(eventTypes).includes(eventType)) {

    throw new Error(
      "Type de manifestation invalide."
    );
  }

  // Verification du titre

  const title = (event.title || "").trim();

  if (!title) {

    throw new Error(
      "Le titre est obligatoire."
    );
  }

  // Verification du budget

  const budget = Number(event.budget || 0);

  if (!Number.isFinite(budget) || budget < 0) {

    throw new Error(
      "Le budget est invalide."
    );
  }

  // Verification des dates

  if (
    event.startDate &&
    event.endDate &&
    event.endDate < event.startDate
  ) {

    throw new Error(
      "La date de fin doit être supérieure ou égale à la date de début."
    );
  }

  // Donnees envoyees a Django

  return {

    title: title,

    event_type: eventType,

    location: event.location || "",

    objectives: event.objectives || "",

    description: event.description || "",

    start_date: event.startDate
      ? `${event.startDate}T00:00:00+01:00`
      : null,

    end_date: event.endDate
      ? `${event.endDate}T23:59:59+01:00`
      : null,

    estimated_budget: budget,

    format: event.format || "ONSITE",

    budget_lines: (event.budgetLines || []).map(line => ({
      label: line.label,
      amount: Number(line.amount) || 0,
    })),

    ...(event.entity ? { entity: Number(event.entity) } : {}),

    room: event.room ? Number(event.room) : null,

  };
}
const N2_API_URL = "/api/m1/n2/events/";

export async function getN2Events() {
  const data = await request(N2_API_URL);

  if (Array.isArray(data)) {
    return data;
  }

  if (Array.isArray(data?.results)) {
    return data.results;
  }

  throw new Error("Format de réponse API invalide.");
}

export function getN2Event(id) {
  return request(`${N2_API_URL}${id}/`);
}

export function decideN2Event(
  id,
  decision,
  comment = "",
  allocatedResources = ""
) {
  return request(
    `${N2_API_URL}${id}/decision/`,
    "POST",
    {
      decision,
      comment: comment.trim(),
      allocated_resources: allocatedResources.trim(),
    }
  );
}

const N3_API_URL = "/api/m1/n3/events/";

// Récupérer les manifestations en attente N3
export async function getN3Events() {
  const data = await request(N3_API_URL);

  if (Array.isArray(data)) {
    return data;
  }

  if (Array.isArray(data?.results)) {
    return data.results;
  }

  throw new Error("Format de réponse API invalide.");
}

// Récupérer les détails d'une manifestation
export function getN3Event(id) {
  return request(`${N3_API_URL}${id}/`);
}

// Accepter ou refuser une manifestation
export function decideN3Event(
  id,
  decision,
  comment = "",
  allocatedBudget = "",
  budgetCode = ""
) {
  const data = {
    decision,
    comment,
  };

  if (decision === "APPROVED") {
    data.allocated_budget = allocatedBudget;
    data.budget_code = budgetCode;
  }

  return request(
    `${N3_API_URL}${id}/decision/`,
    "POST",
    data
  );
}

const AUTH_URL = "/api/m1/auth/";

export function getCurrentUser() {
  return request(`${AUTH_URL}me/`);
}

export async function loginUser(username, password) {
  await request(`${AUTH_URL}csrf/`);

  return request(
    `${AUTH_URL}login/`,
    "POST",
    {
      username,
      password,
    }
  );
}

export function logoutUser() {
  return request(
    `${AUTH_URL}logout/`,
    "POST",
    {}
  );
}
// COMITÉ SCIENTIFIQUE

export async function getCommitteeMembers(eventId) {
  const data = await request(
    `${API_URL}${eventId}/committee/`
  );

  return Array.isArray(data) ? data : data.results || [];
}

export function getCommitteeCandidates(eventId, search = "") {
  return request(
    `${API_URL}${eventId}/committee/candidates/?search=${encodeURIComponent(search)}`
  );
}

export function addCommitteeMember(eventId, data) {
  return request(
    `${API_URL}${eventId}/committee/`,
    "POST",
    data
  );
}

export function updateCommitteeMember(eventId, memberId, data) {
  return request(
    `${API_URL}${eventId}/committee/${memberId}/`,
    "PATCH",
    data
  );
}

export function deleteCommitteeMember(eventId, memberId) {
  return request(
    `${API_URL}${eventId}/committee/${memberId}/`,
    "DELETE"
  );
}

const INVITATIONS_URL = "/api/m1/invitations/";

export async function getInvitations() {
    const data = await request(INVITATIONS_URL);

    return Array.isArray(data)
        ? data
        : data.results || [];
}

export function decideInvitation(id, decision) {
    return request(
        `${INVITATIONS_URL}${id}/decision/`,
        "POST",
        { decision }
    );
}
export async function getExternalInvitations(eventId) {
  const data = await request(
    `${API_URL}${eventId}/external-invitations/`
  );

  return Array.isArray(data) ? data : data.results || [];
}

export function inviteExternalResearcher(eventId, data) {
  return request(
    `${API_URL}${eventId}/external-invitations/`,
    "POST",
    data
  );
}

export function getInvitationDetails(token) {
  return request(`/api/m1/activation/${token}/`);
}

export function activateExternalAccount(data) {
  return request("/api/m1/activation/", "POST", data);
}