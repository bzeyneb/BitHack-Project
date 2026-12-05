const API_URL = "/api/m1/events/";
const N1_API_URL = "/api/m1/n1/events/";
const N4_API_URL = "/api/m1/n4/events/";
const N2_API_URL = "/api/m1/n2/events/";
const N3_API_URL = "/api/m1/n3/events/";
const AUTH_URL = "/api/m1/auth/";
const INVITATIONS_URL = "/api/m1/invitations/";

// ==========================================
// 1. TOKEN CSRF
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

function formatApiError(value) {
  if (typeof value === "string") return value;
  if (Array.isArray(value)) return value.map(formatApiError).join(" ; ");
  if (value && typeof value === "object") {
    return Object.entries(value).map(([key, detail]) =>
      ["detail", "error", "non_field_errors"].includes(key)
        ? formatApiError(detail) : `${key} : ${formatApiError(detail)}`
    ).join(" ; ");
  }
  return "Une erreur est survenue.";
}

async function request(url, method = "GET", data = null) {

  const response = await fetch(url, {
    method,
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

  // Suppression réussie : aucune réponse JSON

  if (response.status === 204) {
    return null;
  }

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
      `Erreur ${response.status} : ${formatApiError(result)}`
    );
  }

  return result;
}

async function getAllEventPages(url) {
  const results = [];
  const seen = new Set();
  const initial = new URL(url, window.location.origin);
  let next = initial.pathname + initial.search;
  while (next) {
    if (seen.has(next)) throw new Error("Pagination API circulaire.");
    seen.add(next);
    const data = await request(next);
    if (Array.isArray(data)) return [...results, ...data];
    if (!Array.isArray(data?.results)) throw new Error("Format de réponse API invalide.");
    results.push(...data.results);
    if (!data.next) break;
    const page = new URL(data.next, new URL(next, window.location.origin));
    if (page.pathname !== initial.pathname) throw new Error("URL de pagination invalide.");
    // Garder le proxy Vite même si Django renvoie son URL absolue.
    next = page.pathname + page.search;
  }
  return results;
}

function requireDecisionComment(decision, comment) {
  if (!["APPROVED", "REJECTED"].includes(decision)) throw new Error("Décision invalide.");
  const value = String(comment ?? "").trim();
  if (!value) throw new Error("Un avis motivé est obligatoire.");
  if (value.length > 5000) throw new Error("Avis limité à 5000 caractères.");
  return value;
}

// ==========================================
// 3. CONVERSION DES DATES
// ==========================================

function formatInputDate(value) {

  if (!value) return "";

  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) {
    return value;
  }

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "";
  }

  const parts = new Intl.DateTimeFormat("fr-FR", {
    timeZone: "Africa/Algiers",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(date);

  const year = parts.find(p => p.type === "year").value;
  const month = parts.find(p => p.type === "month").value;
  const day = parts.find(p => p.type === "day").value;

  return `${year}-${month}-${day}`;
}

function toBackendDate(value, endOfDay = false) {

  if (!value) return null;

  return `${value}T${endOfDay ? "23:59:59" : "00:00:00"}+01:00`;
}

// ==========================================
// 4. RECUPERER LES MANIFESTATIONS
// ==========================================

export async function getEvents() {
  return getAllEventPages(API_URL);
}

// ==========================================
// 5. RECUPERER UNE MANIFESTATION
// ==========================================

export function getEvent(id) {

  return request(`${API_URL}${id}/`);
}

// ==========================================
// 6. CREER UNE MANIFESTATION
// ==========================================

export function createEvent(data) {

  return request(API_URL, "POST", data);
}

// ==========================================
// 7. MODIFIER UNE MANIFESTATION
// ==========================================

export function updateEvent(id, data) {

  return request(
    `${API_URL}${id}/`,
    "PATCH",
    data
  );
}

// ==========================================
// 8. SUPPRIMER UN BROUILLON
// ==========================================

export function deleteEvent(id) {

  return request(
    `${API_URL}${id}/`,
    "DELETE"
  );
}

// ==========================================
// 9. SOUMETTRE UNE MANIFESTATION AU PREMIER NIVEAU
// ==========================================

export function submitEvent(id) {

  return request(
    `${API_URL}${id}/submit/`,
    "POST",
    {}
  );
}

// ==========================================
// 10. CONVERTIR DJANGO VERS REACT
// ==========================================

export function formatEvent(event) {

  const statuses = {
    DRAFT: "Brouillon",
    PENDING_N1: "En attente N1",
    PENDING_N4: "En attente N4",
    PENDING_N2: "En attente N2",
    PENDING_N3: "En attente N3",
    PUBLISHED: "Validé",
    COMPLETED: "Terminé",
    CANCELLED: "Annulé",
  };

  const lastValidation = event.validations?.[0];

  let eventStatus =
    statuses[event.status] ||
    event.status ||
    "Inconnu";

  if (
    event.status === "DRAFT" &&
    lastValidation?.decision === "REJECTED"
  ) {
    eventStatus = `Refusé ${lastValidation.level}`;
  }

  return {

    id: event.id,

    slug: event.slug || "",

    title: event.title || "",

    type: event.event_type_label || event.event_type,

    eventType: event.event_type,
    scope: event.scope || "",
    scopeLabel: event.scope_label || "",
    format: event.format || "IN_PERSON",
    formatLabel: event.format_label || "",
    minimumSubmissionDays: event.minimum_submission_days ?? null,
    budgetItems: Array.isArray(event.budget_items)
      ? event.budget_items.map(item => ({
          id: item.id,
          label: item.label || "",
          amount: String(item.amount ?? ""),
        }))
      : [],

    organizer: event.organizer_name || "",

    institution: event.institution_name || "",

    location: event.location || "",

    startDate: formatInputDate(event.start_date),

    endDate: formatInputDate(event.end_date),

    objectives: event.objectives || "",

    description: event.description || "",

    budget: Number(event.estimated_budget || 0),

    approvedBudget: event.approved_budget == null
      ? null
      : Number(event.approved_budget),

    budgetCode: event.budget_code || "",

    status: eventStatus,

    rawStatus: event.status,

    validationRoute: Array.isArray(event.validation_route)
      ? event.validation_route : [],
    currentValidationLevel: event.current_validation_level ?? null,
    overlap: event.overlap ?? null,

    reason: eventStatus.startsWith("Refusé")
      ? lastValidation?.comment || ""
      : "",

    // ======================================
    // ELIGIBILITE A LA SUPPRESSION
    // ======================================

    canDelete:
      event.status === "DRAFT" &&
      !event.submitted_at &&
      Array.isArray(event.validations) &&
      event.validations.length === 0,

    documents: [],

    validations: event.validations || [],

    // ======================================
    // THEMATIQUES SCIENTIFIQUES
    // ======================================

    themes: Array.isArray(event.themes)
      ? event.themes.map(theme => ({
          id: theme.id,
          name: theme.name || "",
          description: theme.description || "",
        }))
      : [],

    // ======================================
    // APPEL A COMMUNICATIONS
    // ======================================

    submissionStart: formatInputDate(
      event.submission_start
    ),

    submissionDeadline: formatInputDate(
      event.submission_deadline
    ),

    reviewDeadline: formatInputDate(
      event.review_deadline
    ),

    notificationDate: formatInputDate(
      event.notification_date
    ),

    submissionInstructions:
      event.submission_instructions || "",

    hasCallForPapers: Boolean(
      event.submission_start ||
      event.submission_deadline ||
      event.review_deadline ||
      event.notification_date ||
      event.submission_instructions
    ),

    // ======================================
    // HISTORIQUE
    // ======================================

    submittedAt: event.submitted_at,

    createdAt: event.created_at,

    updatedAt: event.updated_at,

    publishedAt: event.published_at,
  };
}

// ==========================================
// 11. CONVERTIR REACT VERS DJANGO
// ==========================================

export function prepareEventData(event) {

  const eventTypes = {
    "Conférence nationale": "NATIONAL_CONFERENCE",
    "Conférence internationale": "INTL_CONFERENCE",
    "Colloque national": "NATIONAL_COLLOQUIUM",
    "Colloque international": "INTL_COLLOQUIUM",
    "École thématique ou école d'été": "THEMATIC_SCHOOL",
    "École thématique ou école d’été": "THEMATIC_SCHOOL",
    "Journée d'étude": "STUDY_DAY",
    "Journée d’études": "STUDY_DAY",
    "Journée d’étude": "STUDY_DAY",
    "Journée d'études": "STUDY_DAY",
    "Séminaire": "SEMINAR",
    "Workshop": "WORKSHOP",
    "Atelier": "WORKSHOP",
    "Workshop ou atelier": "WORKSHOP",
    "Journée doctorale": "DOCTORAL_DAY",
    "Table ronde ou conférence-débat": "ROUND_TABLE",
  };

  const selectedType = event.type || event.eventType || "";
  const eventType = eventTypes[selectedType] || selectedType;

  if (!Object.values(eventTypes).includes(eventType)) {
    throw new Error("Sélectionnez un type officiel de manifestation.");
  }

  // ======================================
  // VALIDATION DU TITRE
  // ======================================

  const title = (event.title || "").trim();

  if (!title) {

    throw new Error(
      "Le titre est obligatoire."
    );
  }

  // ======================================
  // VALIDATION DU BUDGET
  // ======================================

  const budget = Number(event.budget || 0);

  if (!Number.isFinite(budget) || budget < 0) {

    throw new Error(
      "Le budget est invalide."
    );
  }

  // ======================================
  // VALIDATION DES DATES
  // ======================================

  if (
    event.startDate &&
    event.endDate &&
    event.endDate < event.startDate
  ) {

    throw new Error(
      "La date de fin doit être supérieure ou égale à la date de début."
    );
  }

  // ======================================
  // DONNEES PRINCIPALES
  // ======================================

  const data = {

    title,

    event_type: eventType,

    location: (event.location || "").trim(),

    objectives: (event.objectives || "").trim(),

    description: (event.description || "").trim(),

    start_date: toBackendDate(event.startDate),

    end_date: toBackendDate(event.endDate, true),

    estimated_budget: budget,
  };

  // CDC V2 : portée et format
  if (typeof event.scope === "string") {
    data.scope = event.scope;
  }
  if (event.format) {
    data.format = event.format;
  }

  // CDC V2 : budget détaillé
  if (Array.isArray(event.budgetItems)) {
    const labels = new Set();
    data.budget_items = event.budgetItems.map((item, index) => {
      const label = (item.label || "").trim();
      const amount = String(item.amount ?? "").trim();
      if (!label || label.length > 150) {
        throw new Error(`Poste ${index + 1} : libellé obligatoire (150 caractères maximum).`);
      }
      if (!/^\d{1,12}(\.\d{1,2})?$/.test(amount)) {
        throw new Error(`Poste ${index + 1} : montant invalide.`);
      }
      const normalizedLabel = label.toLowerCase();
      if (labels.has(normalizedLabel)) {
        throw new Error(`Le poste "${label}" existe déjà.`);
      }
      labels.add(normalizedLabel);
      return { label, amount };
    });
  }


  // ======================================
  // THEMATIQUES SCIENTIFIQUES
  // ======================================

  if (Array.isArray(event.themes)) {

    const themeNames = new Set();

    data.themes = event.themes.map(theme => {

      const name = (theme.name || "").trim();

      const description =
        (theme.description || "").trim();

      if (!name) {

        throw new Error(
          "Le nom de chaque thématique est obligatoire."
        );
      }

      const normalizedName = name.toLowerCase();

      if (themeNames.has(normalizedName)) {

        throw new Error(
          `La thématique "${name}" existe déjà.`
        );
      }

      themeNames.add(normalizedName);

      return {

        ...(Number.isInteger(theme.id) && theme.id > 0
          ? { id: theme.id }
          : {}),

        name,

        description,
      };
    });
  }

  // ======================================
  // APPEL A COMMUNICATIONS
  // ======================================

  if (typeof event.hasCallForPapers === "boolean") {

    if (!event.hasCallForPapers) {

      data.submission_start = null;

      data.submission_deadline = null;

      data.review_deadline = null;

      data.notification_date = null;

      data.submission_instructions = "";

    } else {

      const calendar = [
        {
          label: "Ouverture des soumissions",
          value: event.submissionStart,
        },
        {
          label: "Clôture des soumissions",
          value: event.submissionDeadline,
        },
        {
          label: "Fin des évaluations",
          value: event.reviewDeadline,
        },
        {
          label: "Notification aux auteurs",
          value: event.notificationDate,
        },
      ];

      let previousDate = "";

      for (const item of calendar) {

        if (!item.value) continue;

        if (
          previousDate &&
          item.value < previousDate
        ) {

          throw new Error(
            `${item.label} : ordre chronologique invalide.`
          );
        }

        if (
          event.startDate &&
          item.value >= event.startDate
        ) {

          throw new Error(
            `${item.label} doit précéder la manifestation.`
          );
        }

        previousDate = item.value;
      }

      data.submission_start = toBackendDate(
        event.submissionStart
      );

      data.submission_deadline = toBackendDate(
        event.submissionDeadline,
        true
      );

      data.review_deadline = toBackendDate(
        event.reviewDeadline,
        true
      );

      data.notification_date = toBackendDate(
        event.notificationDate,
        true
      );

      data.submission_instructions =
        (event.submissionInstructions || "").trim();
    }
  }

  return data;
}

// ==========================================
// 12. VALIDATION N2
// ==========================================

export async function getN2Events() {
  return getAllEventPages(N2_API_URL);
}

export function getN2Event(id) {

  return request(`${N2_API_URL}${id}/`);
}

export async function decideN2Event(
  id,
  decision,
  comment = "",
  allocatedResources = "",
  allocatedBudget = "",
  budgetCode = ""
) {
  const data = {
    decision,
    comment: requireDecisionComment(decision, comment),
    allocated_resources: allocatedResources.trim(),
  };
  if (decision === "APPROVED") {
    if (allocatedBudget != null && String(allocatedBudget).trim() !== "") {
      data.allocated_budget = String(allocatedBudget).trim();
    }
    if (String(budgetCode ?? "").trim()) {
      data.budget_code = String(budgetCode).trim();
    }
  }
  return request(`${N2_API_URL}${id}/decision/`, "POST", data);
}

// ==========================================
// 13. VALIDATION N3
// ==========================================

export async function getN3Events() {
  return getAllEventPages(N3_API_URL);
}

export function getN3Event(id) {

  return request(`${N3_API_URL}${id}/`);
}

export async function decideN3Event(
  id,
  decision,
  comment = "",
  allocatedBudget = "",
  budgetCode = ""
) {

  const data = {
    decision,
    comment: requireDecisionComment(decision, comment),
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

// ==========================================
// 14. AUTHENTIFICATION
// ==========================================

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

// ==========================================
// 15. COMITE SCIENTIFIQUE
// ==========================================

export async function getCommitteeMembers(eventId) {

  const data = await request(
    `${API_URL}${eventId}/committee/`
  );

  return Array.isArray(data)
    ? data
    : data?.results || [];
}

export function getCommitteeCandidates(
  eventId,
  search = ""
) {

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

export function updateCommitteeMember(
  eventId,
  memberId,
  data
) {

  return request(
    `${API_URL}${eventId}/committee/${memberId}/`,
    "PATCH",
    data
  );
}

export function deleteCommitteeMember(
  eventId,
  memberId
) {

  return request(
    `${API_URL}${eventId}/committee/${memberId}/`,
    "DELETE"
  );
}

// ==========================================
// 16. INVITATIONS DES CHERCHEURS
// ==========================================

export async function getInvitations() {

  const data = await request(INVITATIONS_URL);

  return Array.isArray(data)
    ? data
    : data?.results || [];
}

export function decideInvitation(id, decision) {

  return request(
    `${INVITATIONS_URL}${id}/decision/`,
    "POST",
    { decision }
  );
}

// ==========================================
// 17. INVITATIONS EXTERNES
// ==========================================

export async function getExternalInvitations(eventId) {

  const data = await request(
    `${API_URL}${eventId}/external-invitations/`
  );

  return Array.isArray(data)
    ? data
    : data?.results || [];
}

export function inviteExternalResearcher(
  eventId,
  data
) {

  return request(
    `${API_URL}${eventId}/external-invitations/`,
    "POST",
    data
  );
}

// ==========================================
// 18. ACTIVATION DES COMPTES EXTERNES
// ==========================================

export function getInvitationDetails(token) {

  return request(
    `/api/m1/activation/${token}/`
  );
}

export function activateExternalAccount(data) {

  return request(
    "/api/m1/activation/",
    "POST",
    data
  );
}


// ==========================================
// 19. CDC V2 - REFERENTIEL ET CALENDRIER
// ==========================================

export function getEV01Config() {
  return request("/api/m1/ev01/config/");
}

export function getCalendarWarnings(startDate, endDate) {
  const params = new URLSearchParams({
    start_date: startDate,
    end_date: endDate,
  });
  return request(`/api/m1/ev01/calendar/?${params.toString()}`);
}
// ==========================================
// 20. EV-03 - VALIDATION N1 ET N4
// ==========================================

async function getFirstLevelEvents(url) {
  return getAllEventPages(url);
}

export function getN1Events() {
  return getFirstLevelEvents(N1_API_URL);
}

export function getN1Event(id) {
  return request(`${N1_API_URL}${id}/`);
}

export async function decideN1Event(id, decision, comment = "") {
  return request(`${N1_API_URL}${id}/decision/`, "POST", {
    decision, comment: requireDecisionComment(decision, comment),
  });
}

export function getN4Events() {
  return getFirstLevelEvents(N4_API_URL);
}

export function getN4Event(id) {
  return request(`${N4_API_URL}${id}/`);
}

export async function decideN4Event(id, decision, comment = "") {
  return request(`${N4_API_URL}${id}/decision/`, "POST", {
    decision, comment: requireDecisionComment(decision, comment),
  });
}

// ==========================================
// 21. DOSSIER DOCUMENTAIRE
// ==========================================

function documentBaseUrl(eventId) {
  if (!/^\d+$/.test(String(eventId))) {
    throw new Error("Identifiant de manifestation invalide.");
  }
  return `${API_URL}${eventId}/documents/`;
}

function documentUrl(eventId, documentId, action) {
  if (!/^\d+$/.test(String(documentId))) {
    throw new Error("Identifiant de document invalide.");
  }
  return `${documentBaseUrl(eventId)}${documentId}/${action}/`;
}

export function getEventDocuments(eventId) {
  return request(documentBaseUrl(eventId));
}

export async function uploadEventDocument(eventId, file, category = "DOSSIER") {
  if (!(file instanceof File) || file.size === 0) {
    throw new Error("Sélectionnez un fichier non vide.");
  }
  if (!/\.(pdf|doc|docx)$/i.test(file.name)) {
    throw new Error("Formats autorisés : PDF, DOC et DOCX.");
  }
  if (file.size > 10 * 1024 * 1024) {
    throw new Error("La taille maximale est de 10 Mo.");
  }
  const form = new FormData();
  form.append("file", file);
  form.append("category", category);
  const response = await fetch(documentBaseUrl(eventId), {
    method: "POST",
    credentials: "include",
    headers: {
      Accept: "application/json",
      "X-CSRFToken": getCSRFToken(),
    },
    body: form,
  });
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error(`Réponse Django invalide (HTTP ${response.status}).`);
  }
  if (!response.ok) {
    throw new Error(`Erreur ${response.status} : ${formatApiError(result)}`);
  }
  return result;
}

export function deleteEventDocument(eventId, documentId) {
  return request(documentUrl(eventId, documentId, "delete"), "DELETE");
}

export function downloadEventDocument(eventId, documentId) {
  const link = document.createElement("a");
  link.href = documentUrl(eventId, documentId, "download");
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  document.body.appendChild(link);
  link.click();
  link.remove();
}

export function previewEventDocument(eventId, documentId) {
  window.open(
    `${documentUrl(eventId, documentId, "download")}?preview=1`,
    "_blank",
    "noopener,noreferrer"
  );
}
// ==========================================
// EV04 - DETECTION DES CHEVAUCHEMENTS RG15
// ==========================================

export function getOverlapWarnings({
  scope,
  startDate,
  endDate,
  eventId = null
}) {
  if (!scope || !startDate || !endDate) {
    throw new Error("Portée et dates obligatoires.");
  }

  if (endDate < startDate) {
    throw new Error("Période invalide.");
  }

  const params = new URLSearchParams({
    scope,
    start_date: startDate,
    end_date: endDate
  });

  if (eventId != null) {
    params.set("event_id", String(eventId));
  }

  return request(
    `/api/m1/agenda/conflicts/?${params.toString()}`
  );
}

// ==========================================
// 22. EV04 - AGENDA SCIENTIFIQUE
// ==========================================

function agendaUrl(baseUrl, filters = {}) {
  const params = new URLSearchParams();
  const fields = {
    faculty: filters.faculty,
    event_type: filters.eventType,
    start_date: filters.startDate,
    end_date: filters.endDate,
  };
  Object.entries(fields).forEach(([key, value]) => {
    if (value != null && value !== "") params.set(key, String(value));
  });
  const query = params.toString();
  return query ? `${baseUrl}?${query}` : baseUrl;
}

export function getInternalAgenda(filters = {}) {
  return request(agendaUrl("/api/m1/agenda/", filters));
}

export async function getPublicAgenda(filters = {}) {
  const response = await fetch(agendaUrl("/api/m1/public/agenda/", filters), {
    method: "GET",
    credentials: "omit",
    headers: { Accept: "application/json" },
  });
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error(`Réponse agenda invalide (HTTP ${response.status}).`);
  }
  if (!response.ok) throw new Error(formatApiError(result));
  return result;
}