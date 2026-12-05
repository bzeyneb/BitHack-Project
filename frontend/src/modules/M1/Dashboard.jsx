import { useState, useEffect, useRef } from "react";

import {
  getEvents,
  formatEvent,
  createEvent,
  updateEvent,
  deleteEvent,
  submitEvent,
  prepareEventData
} from "./api";

import Sidebar from "./Sidebar";
import Header from "./Header";
import Statistics from "./Statistics";
import EventList from "./EventList";
import ValidationTimeline from "./ValidationTimeline";
import CreateEvent from "./CreateEvent";
import ScientificCommittee from "./ScientificCommittee";
import Agenda from "./Agenda";

import "./M1.css";

function Dashboard({ user }) {

  const [page, setPage] = useState("home");

  const [events, setEvents] = useState([]);

  const [loading, setLoading] = useState(true);

  const [loadError, setLoadError] = useState(false);

  const [saving, setSaving] = useState(false);

  const [deletingId, setDeletingId] = useState(null);

  const [error, setError] = useState("");

  const [success, setSuccess] = useState("");

  const [selectedEventId, setSelectedEventId] = useState(null);

  const [editingEvent, setEditingEvent] = useState(null);

  const savingRef = useRef(false);
  const [initialStep, setInitialStep] = useState(0);

  // ==========================================
  // CHARGER LES MANIFESTATIONS
  // ==========================================

  async function loadEvents() {

    setLoading(true);
    setLoadError(false);
    setError("");

    try {

      const data = await getEvents();

      const formattedEvents = data.map(formatEvent);

      setEvents(formattedEvents);

      setSelectedEventId(previous =>
        formattedEvents.some(event => event.id === previous)
          ? previous
          : formattedEvents[0]?.id ?? null
      );

    } catch (err) {

      setLoadError(true);

      setError(
        err.message ||
        "Impossible de charger les manifestations."
      );

    } finally {

      setLoading(false);
    }
  }

  useEffect(() => {

    loadEvents();

  }, []);

  // ==========================================
  // NAVIGATION
  // ==========================================

  function navigate(nextPage) {

    if (savingRef.current) return;

    setError("");
    setSuccess("");
    setEditingEvent(null);
    setInitialStep(0);
    setPage(nextPage);
  }

  // ==========================================
  // ACTUALISER UNE MANIFESTATION
  // ==========================================

  function refreshEvent(rawEvent) {

    const formatted = formatEvent(rawEvent);

    setEvents(previous => [
      formatted,
      ...previous.filter(event => event.id !== formatted.id)
    ]);

    setSelectedEventId(formatted.id);

    return formatted;
  }

  // ==========================================
  // DEBUT D'UNE OPERATION
  // ==========================================

  function beginOperation() {

    if (savingRef.current) return false;

    savingRef.current = true;

    setSaving(true);
    setError("");
    setSuccess("");

    return true;
  }

  // ==========================================
  // FIN D'UNE OPERATION
  // ==========================================

  function endOperation() {

    savingRef.current = false;

    setSaving(false);
  }

  // ==========================================
  // CREER ET SOUMETTRE UNE MANIFESTATION
  // ==========================================

  async function addEvent(event) {
    // Une nouvelle manifestation doit d'abord devenir un brouillon.
    return saveDraft(event);
  }

  // ==========================================
  // SAUVEGARDER UN BROUILLON
  // ==========================================

  async function saveDraft(event) {

    if (!beginOperation()) return false;

    try {

      const data = prepareEventData(event);

      let response;

      if (event.id) {

        response = await updateEvent(event.id, data);

      } else {

        response = await createEvent(data);
      }

      const formatted = refreshEvent(response);
      setInitialStep(3);
      setEditingEvent(formatted);
      setPage("create");
      setSuccess("Brouillon enregistré. Vous pouvez ajouter vos documents.");

      return true;

    } catch (err) {

      setError(
        err.message ||
        "Impossible d'enregistrer le brouillon."
      );

      return false;

    } finally {

      endOperation();
    }
  }

  // ==========================================
  // OUVRIR UN BROUILLON POUR MODIFICATION
  // ==========================================

  function editEvent(event) {

    if (savingRef.current) return;

    if (event.rawStatus !== "DRAFT") {

      setError(
        "Cette manifestation ne peut pas être modifiée."
      );

      return;
    }

    setError("");
    setSuccess("");

    setInitialStep(0);
    setEditingEvent(event);

    setPage("create");
  }

  // ==========================================
  // MODIFIER ET SOUMETTRE A NOUVEAU
  // ==========================================

  async function updateExistingEvent(event) {

    if (!beginOperation()) return false;

    try {

      if (!event.id) {

        throw new Error(
          "Identifiant de manifestation manquant."
        );
      }

      const data = prepareEventData(event);

      const updated = await updateEvent(
        event.id,
        data
      );

      const formatted = refreshEvent(updated);

      setEditingEvent(formatted);

      const response = await submitEvent(event.id);

      refreshEvent(response.event);

      setEditingEvent(null);

      setPage("events");

      setSuccess(
        response.message || "Manifestation mise à jour et soumise."
      );

      return true;

    } catch (err) {

      setError(
        err.message ||
        "Impossible de soumettre la manifestation."
      );

      return false;

    } finally {

      endOperation();
    }
  }

  // ==========================================
  // SUPPRIMER UN BROUILLON
  // ==========================================

  async function handleDeleteEvent(event) {

    if (savingRef.current || loading) return false;

    if (!event.canDelete) {

      setError(
        "Cette manifestation ne peut pas être supprimée."
      );

      return false;
    }

    // Confirmation avant suppression définitive

    const confirmed = window.confirm(
      `Voulez-vous supprimer définitivement le brouillon :\n\n` +
      `"${event.title}" ?\n\n` +
      `Cette action est irréversible.`
    );

    if (!confirmed) return false;

    if (!beginOperation()) return false;

    setDeletingId(event.id);

    try {

      // Suppression réelle dans PostgreSQL

      await deleteEvent(event.id);

      // Actualiser la liste après succès du Backend

      const remainingEvents = events.filter(
        item => item.id !== event.id
      );

      setEvents(remainingEvents);

      // Actualiser la manifestation sélectionnée

      setSelectedEventId(previous =>
        remainingEvents.some(item => item.id === previous)
          ? previous
          : remainingEvents[0]?.id ?? null
      );

      if (editingEvent?.id === event.id) {

        setEditingEvent(null);
      }

      setSuccess(
        "Le brouillon a été supprimé définitivement."
      );

      return true;

    } catch (err) {

      // En cas de refus du Backend,
      // conserver le brouillon dans la liste.

      setError(
        err.message ||
        "Impossible de supprimer ce brouillon."
      );

      return false;

    } finally {

      setDeletingId(null);

      endOperation();
    }
  }

  // ==========================================
  // AFFICHAGE DU DASHBOARD
  // ==========================================

  return (

    <div className="m1-dashboard">

      <Sidebar
        page={page}
        setPage={navigate}
        user={user}
      />

      <main className="m1-content">

        {/* CHARGEMENT */}

        {loading && (

          <div className="m1-loading">

            Chargement des manifestations...

          </div>

        )}

        {/* OPERATION EN COURS */}

        {saving && (

          <div className="m1-loading">

            {deletingId !== null
              ? "Suppression du brouillon..."
              : "Enregistrement en cours..."}

          </div>

        )}

        {/* MESSAGE D'ERREUR */}

        {error && (

          <div
            className="m1-form-error"
            role="alert"
          >

            <p>{error}</p>

            {loadError && (

              <button
                type="button"
                className="m1-secondary-btn"
                onClick={loadEvents}
                disabled={saving || loading}
              >

                Réessayer

              </button>

            )}

          </div>

        )}

        {/* MESSAGE DE SUCCES */}

        {success && (

          <div
            className="m1-dashboard-success"
            role="status"
          >

            <span>{success}</span>

            <button
              type="button"
              aria-label="Fermer le message"
              onClick={() => setSuccess("")}
            >

              ×

            </button>

          </div>

        )}

        {/* ==================================
            PAGE ACCUEIL
        ================================== */}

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

        {/* ==================================
            MES MANIFESTATIONS
        ================================== */}

        {page === "events" && (

          <>

            <div className="m1-events-toolbar">

              <button
                type="button"
                className="m1-secondary-btn"
                onClick={loadEvents}
                disabled={loading || saving}
              >

                Actualiser

              </button>

              <button
                type="button"
                className="m1-create-btn"
                onClick={() => navigate("create")}
                disabled={saving || loading || loadError}
              >

                + Nouvelle manifestation

              </button>

            </div>

            {!loading && !loadError && (

              <>

                <EventList
                  events={events}
                  onSelectEvent={setSelectedEventId}
                  onEditEvent={editEvent}
                  onDeleteEvent={handleDeleteEvent}
                  deletingId={deletingId}
                  saving={saving}
                />

                <ValidationTimeline
                  events={events}
                  selectedId={selectedEventId}
                  setSelectedId={setSelectedEventId}
                />

              </>

            )}

          </>

        )}

        {/* ==================================
            CREATION / MODIFICATION
        ================================== */}

        {page === "create" && (

          <CreateEvent

            key={editingEvent?.id || "new"}

            initialStep={initialStep}
            onAddEvent={addEvent}

            onUpdateEvent={updateExistingEvent}

            onSaveDraft={saveDraft}

            editingEvent={editingEvent}

            user={user}

            onCancel={() => navigate("events")}

            saving={saving}

          />

        )}

        {/* EV04 - AGENDA SCIENTIFIQUE */}
        {page === "agenda" && <Agenda />}

        {/* ==================================
            COMITE SCIENTIFIQUE
        ================================== */}

        {page === "committee" &&
          !loading &&
          !loadError && (

          <ScientificCommittee events={events} />

        )}

        {/* ==================================
            NOTIFICATIONS
        ================================== */}

        {page === "notifications" && (

          <section className="m1-create-event">

            <h2>Notifications</h2>

            <p>
              Le centre de notifications n'est pas
              encore disponible.
            </p>

          </section>

        )}

      </main>

    </div>
  );
}

export default Dashboard;