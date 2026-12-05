
import { useState, useEffect, useRef } from "react";
import DashboardTabs from "./DashboardTabs";
import {
  getEvents,
  formatEvent,
  createEvent,
  updateEvent,
  submitEvent,
  prepareEventData,
} from "./api.js";

import Sidebar from "./Sidebar";
import Header from "./Header";
import Statistics from "./Statistics";
import NotificationsPage from "../notifications/NotificationsPage";
import EventList from "./EventList";
import ValidationTimeline from "./ValidationTimeline";
import CreateEvent from "./CreateEvent";
import ScientificCommittee from "./ScientificCommittee";

import "./M1.css";

function Dashboard({ user, embedded = false }) {
  const [page, setPage] = useState("home");
  const [events, setEvents] = useState([]);

  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const [selectedEventId, setSelectedEventId] =
    useState(null);

  const [editingEvent, setEditingEvent] =
    useState(null);

  const savingRef = useRef(false);


// RECUPERER LES MANIFESTATIONS

function applyEvents(data) {
  const formattedEvents = data.map(formatEvent);

  setEvents(formattedEvents);

  setSelectedEventId(previousId => {
    const exists = formattedEvents.some(
      event => event.id === previousId
    );

    return exists
      ? previousId
      : formattedEvents[0]?.id ?? null;
  });
}

// Actualisation manuelle
async function loadEvents() {
  setLoading(true);
  setLoadError(false);
  setError("");

  try {
    const data = await getEvents();

    applyEvents(data);

  } catch (err) {
    console.error(err);

    setLoadError(true);

    setError(
      "Impossible de récupérer les manifestations : "
      + err.message
    );

  } finally {
    setLoading(false);
  }
}

// Chargement initial
useEffect(() => {
  let active = true;

  async function fetchInitialEvents() {
    try {
      const data = await getEvents();

      if (active) {
        applyEvents(data);
      }

    } catch (err) {
      if (active) {
        console.error(err);

        setLoadError(true);

        setError(
          "Impossible de récupérer les manifestations : "
          + err.message
        );
      }

    } finally {
      if (active) {
        setLoading(false);
      }
    }
  }

  fetchInitialEvents();

  return () => {
    active = false;
  };
}, []);


  // NAVIGATION

  function navigate(newPage) {
    if (savingRef.current) return;

    setEditingEvent(null);
    setPage(newPage);
  }

  // ACTUALISER UNE MANIFESTATION

  function refreshEvent(event) {
    const formatted = formatEvent(event);

    setEvents(previous => [
      formatted,
      ...previous.filter(
        item => item.id !== formatted.id
      ),
    ]);

    setSelectedEventId(formatted.id);

    return formatted;
  }

  // CREATION ET SOUMISSION

  async function addEvent(newEvent) {
    if (savingRef.current) return false;

    let createdEvent = null;

    try {
      savingRef.current = true;
      setSaving(true);
      setError("");

      if (newEvent.documents?.length > 0) {
        throw new Error(
          "Le stockage des documents PDF et Word n'est pas encore connecté."
        );
      }

      const data = prepareEventData(newEvent);

      createdEvent = await createEvent(data);

      refreshEvent(createdEvent);

      const response = await submitEvent(
        createdEvent.id
      );

      refreshEvent(response.event);

      setEditingEvent(null);
      setPage("events");

      localStorage.removeItem("m1-draft");

      return true;

    } catch (err) {
      console.error(err);

      if (createdEvent) {
        setEditingEvent(
          formatEvent(createdEvent)
        );

        setError(
          "Le brouillon est enregistré. "
          + "La soumission a échoué : "
          + err.message
        );

      } else {
        setError(err.message);
      }

      return false;

    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  }

  // ENREGISTRER UN BROUILLON

  async function saveDraft(event) {
    if (savingRef.current) return false;

    try {
      savingRef.current = true;
      setSaving(true);
      setError("");

      if (event.documents?.length > 0) {
        throw new Error(
          "Le stockage des documents n'est pas encore connecté."
        );
      }

      const data = prepareEventData(event);

      const saved = event.id
        ? await updateEvent(event.id, data)
        : await createEvent(data);

      refreshEvent(saved);

      setEditingEvent(null);
      setPage("events");

      localStorage.removeItem("m1-draft");

      return true;

    } catch (err) {
      console.error(err);

      setError(err.message);

      return false;

    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  }

  // OUVRIR LA MODIFICATION

  function editEvent(event) {
    if (savingRef.current) return;

    const allowedStatuses = [
      "Brouillon",
      "Refusé N2",
      "Refusé N3",
    ];

    if (!allowedStatuses.includes(event.status)) {
      return;
    }

    setError("");
    setEditingEvent(event);
    setPage("create");
  }

  // MODIFIER ET RESOUMETTRE

  async function updateExistingEvent(updatedEvent) {
    if (savingRef.current) return false;

    try {
      savingRef.current = true;
      setSaving(true);
      setError("");

      if (updatedEvent.documents?.length > 0) {
        throw new Error(
          "Le stockage des documents n'est pas encore connecté."
        );
      }

      const data = prepareEventData(updatedEvent);

      const updated = await updateEvent(
        updatedEvent.id,
        data
      );

      refreshEvent(updated);

      const response = await submitEvent(
        updatedEvent.id
      );

      refreshEvent(response.event);

      setEditingEvent(null);
      setPage("events");

      localStorage.removeItem("m1-draft");

      return true;

    } catch (err) {
      console.error(err);

      setError(err.message);

      return false;

    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  }

  // INTERFACE GRAPHIQUE

  return (
  <div
    className={
      embedded
        ? "m1-embedded-layout"
        : "m1-layout"
    }
  >

    {!embedded && (
      <Sidebar
        page={page}
        setPage={navigate}
        user={user}
      />
    )}

    <div
      className={
        embedded
          ? "m1-embedded-content"
          : "m1-content"
      }
    >

      {embedded && (
        <DashboardTabs
          page={page}
          setPage={navigate}
          saving={saving}
        />
      )}

        {/* CHARGEMENT */}

        {loading && (
          <p className="m1-loading" role="status">
            Chargement des manifestations...
          </p>
        )}

        {/* ENREGISTREMENT */}

        {saving && (
          <p className="m1-loading" role="status">
            Enregistrement en cours...
          </p>
        )}

        {/* ERREURS */}

        {error && (
          <div className="m1-error" role="alert">

            <strong>
              Une erreur est survenue.
            </strong>

            <p>{error}</p>

            {loadError ? (
              <button
                type="button"
                onClick={loadEvents}
                disabled={saving || loading}
              >
                Réessayer
              </button>
            ) : (
              <button
                type="button"
                onClick={() => setError("")}
              >
                Fermer
              </button>
            )}

          </div>
        )}

        {/* ACCUEIL */}

        {page === "home" && (
          <>
            <Header
              setPage={navigate}
              user={user}
            />

            {!loading && !loadError && (
              <Statistics events={events} />
            )}
          </>
        )}

        {/* MES EVENEMENTS */}

        {page === "events" && (
          <>
            <h1>
              Mes manifestations scientifiques
            </h1>

            <button
              type="button"
              className="m1-refresh-btn"
              onClick={loadEvents}
              disabled={loading || saving}
            >
              {loading
                ? "Chargement..."
                : "Actualiser"}
            </button>

            {!loading && !loadError && (
              <div className="m1-dashboard-grid">

                <EventList
                  events={events}
                  onSelectEvent={setSelectedEventId}
                  onEditEvent={editEvent}
                />

                <ValidationTimeline
                  events={events}
                  selectedId={selectedEventId}
                  setSelectedId={setSelectedEventId}
                />

              </div>
            )}
          </>
        )}

        {/* CREATION ET MODIFICATION */}

        {page === "create" && (
          <CreateEvent
            key={editingEvent?.id || "new"}
            onAddEvent={addEvent}
            onSaveDraft={saveDraft}
            onUpdateEvent={updateExistingEvent}
            user={user}
            editingEvent={editingEvent}
            onCancel={() => navigate("events")}
            saving={saving}
          />
        )}

        {/* COMITE SCIENTIFIQUE */}

        {page === "committee" &&
          !loading &&
          !loadError && (
            <ScientificCommittee events={events} />
          )}

        {/* NOTIFICATIONS */}

        {page === "notifications" && <NotificationsPage />}

                 </div>

    </div>
  );
}

export default Dashboard;