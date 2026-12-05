const BASE = "/api/m1/";

function csrf() {
  const c = document.cookie.split("; ").find((r) => r.startsWith("csrftoken="));
  return c ? decodeURIComponent(c.split("=")[1]) : "";
}

async function req(path, method = "GET", data = null) {
  const res = await fetch(BASE + path, {
    method,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      "X-CSRFToken": csrf(),
    },
    ...(data !== null && { body: JSON.stringify(data) }),
  });
  if (res.status === 204) return null;
  const text = await res.text();
  let body = null;
  try { body = text ? JSON.parse(text) : null; } catch { /* ignore */ }
  if (!res.ok) {
    const msg = body?.error || (body && JSON.stringify(body)) || `Erreur ${res.status}`;
    const e = new Error(msg);
    e.status = res.status;
    e.body = body;
    throw e;
  }
  return body;
}

const qs = (o) => {
  const p = new URLSearchParams();
  Object.entries(o).forEach(([k, v]) => v && p.set(k, v));
  const s = p.toString();
  return s ? `?${s}` : "";
};

// EV-01/EV-04
export const getRawEvent = (id) => req(`events/${id}/`);
export const getOverlaps = (eventId) => req(`ev04/overlaps/${qs({ event_id: eventId })}`);
export const getInternalAgenda = (f = {}) => req(`agenda/internal/${qs(f)}`);

// EV-08
export const getEntityRooms = (start, end, eventId) =>
  req(`rooms/entity/${qs({ start_date: start, end_date: end, event_id: eventId })}`);
export const getR13Rooms = (start, end, eventId) =>
  req(`rooms/r13/${qs({ start_date: start, end_date: end, event_id: eventId })}`);
export const setEventRoom = (eventId, roomId) =>
  req(`events/${eventId}/room/`, "POST", { room_id: roomId });

// EV-06
export const getOrganizing = (eventId) => req(`events/${eventId}/organizing/`);
export const addOrganizing = (eventId, data) => req(`events/${eventId}/organizing/`, "POST", data);
export const updateOrganizing = (eventId, id, role) =>
  req(`events/${eventId}/organizing/${id}/`, "PATCH", { role });
export const removeOrganizing = (eventId, id) =>
  req(`events/${eventId}/organizing/${id}/`, "DELETE");
export const getMyOrganizing = () => req("my-organizing/");
export const scanBadge = (eventId, reference) =>
  req(`events/${eventId}/checkin/`, "POST", { reference });
export const getCheckinStats = (eventId) => req(`events/${eventId}/checkin/`);

// EV-09 / EV-10
export const duplicateEvent = (id, data = {}) => req(`events/${id}/duplicate/`, "POST", data);
export const cancelEvent = (id, reason) => req(`events/${id}/cancel/`, "POST", { reason });
export const postponeEvent = (id, data) => req(`events/${id}/postpone/`, "POST", data);
