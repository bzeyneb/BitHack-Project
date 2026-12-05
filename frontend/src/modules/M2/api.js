
const BASE_URL = "/api/m1/public/events/";

// ==========================================
// COMMUNICATION AVEC DJANGO
// ==========================================

async function get(url, signal) {

  const response = await fetch(url, {
    method: "GET",
    credentials: "omit",
    signal,

    headers: {
      Accept: "application/json",
    },
  });

  if (response.status === 404) {
    throw new Error(
      "Cette manifestation est introuvable ou non publiée."
    );
  }

  if (!response.ok) {
    throw new Error(
      `Erreur serveur (HTTP ${response.status}).`
    );
  }

  return response.json();
}

// ==========================================
// CATALOGUE PUBLIC ET FILTRES
// ==========================================

export async function publicEvents(
  filters = {},
  signal
) {

  const params = new URLSearchParams();

  if (filters.search?.trim()) {
    params.set("search", filters.search.trim());
  }

  if (filters.event_type) {
    params.set("event_type", filters.event_type);
  }

  if (filters.submission_status) {
    params.set(
      "submission_status",
      filters.submission_status
    );
  }

  let url = BASE_URL;

  if (params.toString()) {
    url += `?${params.toString()}`;
  }

  const events = [];
  const seen = new Set();

  while (url) {

    if (seen.has(url)) {
      throw new Error("Pagination invalide.");
    }

    seen.add(url);

    const data = await get(url, signal);

    if (Array.isArray(data)) {
      return [...events, ...data];
    }

    if (!Array.isArray(data?.results)) {
      throw new Error("Réponse API invalide.");
    }

    events.push(...data.results);

    if (!data.next) break;

    const next = new URL(
      data.next,
      window.location.origin
    );

    if (next.pathname !== BASE_URL) {
      throw new Error("Pagination invalide.");
    }

    url = next.pathname + next.search;
  }

  return events;
}

// ==========================================
// DETAIL D'UNE MANIFESTATION
// ==========================================

export function publicEvent(slug, signal) {

  if (!slug) {
    throw new Error("Manifestation non spécifiée.");
  }

  return get(
    `${BASE_URL}${encodeURIComponent(slug)}/`,
    signal
  );
}
