
import { useState, useEffect } from "react";

import {
  FileText,
  Clock,
  CalendarDays,
  MapPin,
  CheckCircle,
  XCircle,
  RefreshCw,
  Building2,
} from "lucide-react";

import {
  getN2Events,
  decideN2Event,
} from "./api.js";

import "./M1.css";

function N2Validation() {

  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [selectedEvent, setSelectedEvent] = useState(null);
  const [decision, setDecision] = useState("");
  const [comment, setComment] = useState("");
  const [resources, setResources] = useState("");

  async function loadEvents() {

    setLoading(true);
    setError("");

    try {

      const data = await getN2Events();

      setEvents(data);

    } catch (err) {

      setError(err.message);

    } finally {

      setLoading(false);

    }
  }


useEffect(() => {
  let active = true;

  async function fetchInitialEvents() {
    try {
      const data = await getN2Events();

      if (active) {
        setEvents(data);
      }

    } catch (err) {
      if (active) {
        setError(err.message);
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


  function openDecision(event, type) {

    setSelectedEvent(event);
    setDecision(type);
    setComment("");
    setResources("");
    setError("");
    setSuccess("");

  }

  function closeDecision() {

    if (saving) return;

    setSelectedEvent(null);
    setDecision("");
    setComment("");
    setResources("");

  }

  async function confirmDecision() {

    if (!selectedEvent || saving) return;

    if (!comment.trim() || (decision === "APPROVED" && !resources.trim())) {

      setError("Veuillez renseigner votre avis motivé et, en cas d’accord, les ressources.");

      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {

      const result = await decideN2Event(
        selectedEvent.id,
        decision,
        comment.trim(), resources.trim()
      );

      setEvents((previous) =>
        previous.filter(
          (event) => event.id !== selectedEvent.id
        )
      );

      setSuccess(result.message);

      setSelectedEvent(null);
      setDecision("");
      setComment("");
    setResources("");

    } catch (err) {

      setError(err.message);

    } finally {

      setSaving(false);

    }
  }

  function formatDate(date) {

    if (!date) return "Non renseignée";

    return new Date(date).toLocaleDateString("fr-FR", {
      timeZone: "Africa/Algiers",
    });

  }

  return (

    <div className="n2-container">

      {/* En-tête */}

      <div className="n2-header">

        <div>

          <span className="n2-label">
            <Building2 size={16} />
            Niveau N2 — Faculté
          </span>

          <h1>Espace de validation</h1>

          <p>
            Consultez et examinez les manifestations
            scientifiques de votre faculté.
          </p>

        </div>

        <button
          className="n2-refresh"
          onClick={loadEvents}
          disabled={loading || saving}
        >
          <RefreshCw size={18} />
          Actualiser
        </button>

      </div>

      {/* Statistiques */}

      <div className="n2-stats">

        <div className="n2-stat-card">

          <FileText size={25} />

          <div>
            <p>Dossiers à traiter</p>
            <h2>{events.length}</h2>
          </div>

        </div>

        <div className="n2-stat-card">

          <Clock size={25} />

          <div>
            <p>En attente N2</p>
            <h2>{events.length}</h2>
          </div>

        </div>

      </div>

      {/* Messages */}

      {error && (
        <div className="n2-error">
          {error}
        </div>
      )}

      {success && (
        <div className="n2-success">
          <CheckCircle size={20} />
          {success}
        </div>
      )}

      <h2 className="n2-section-title">
        Manifestations à examiner
      </h2>

      {loading && (
        <p>Chargement des manifestations...</p>
      )}

      {!loading && !error && events.length === 0 && (

        <div className="n2-empty">

          <CheckCircle size={45} />

          <h3>Aucun dossier en attente</h3>

          <p>
            Toutes les manifestations ont été traitées
            ou aucun dossier ne vous est encore attribué.
          </p>

        </div>

      )}

      {/* Liste des manifestations */}

      {!loading && (

        <div className="n2-event-grid">

          {events.map((event) => (

            <article
              className="n2-event-card"
              key={event.id}
            >

              <div className="n2-card-top">

                <span className="n2-event-type">
                  {event.event_type_label}
                </span>

                <span className="n2-status">
                  En attente N2
                </span>

              </div>

              <h3>{event.title}</h3>

              <p>
                Organisateur : {event.organizer_name}
              </p>

              <p>
                Institution : {event.institution_name}
              </p>

              <div className="n2-event-info">

                <CalendarDays size={17} />

                {formatDate(event.start_date)}
                {" — "}
                {formatDate(event.end_date)}

              </div>

              <div className="n2-event-info">

                <MapPin size={17} />

                {event.location || "Non renseigné"}

              </div>

              <div className="n2-objectives">

                <h4>Objectifs scientifiques</h4>

                <p>
                  {event.objectives || "Non renseignés"}
                </p>

              </div>

              <div className="n2-budget">

                <span>Budget estimé</span>

                <strong>
                  {Number(
                    event.estimated_budget || 0
                  ).toLocaleString("fr-FR")} DA
                </strong>

              </div>

              <div className="n2-actions">

                <button
                  className="n2-approve"
                  disabled={saving}
                  onClick={() =>
                    openDecision(event, "APPROVED")
                  }
                >
                  <CheckCircle size={18} />
                  Accepter
                </button>

                <button
                  className="n2-reject"
                  disabled={saving}
                  onClick={() =>
                    openDecision(event, "REJECTED")
                  }
                >
                  <XCircle size={18} />
                  Refuser
                </button>

              </div>

            </article>

          ))}

        </div>

      )}

      {/* Fenêtre de confirmation */}

      {selectedEvent && (

        <div className="n2-modal-overlay">

          <div
            className="n2-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="n2-modal-title"
          >

            <h2 id="n2-modal-title">

              {decision === "APPROVED"
                ? "Accepter la manifestation"
                : "Refuser la manifestation"}

            </h2>

            <h3>{selectedEvent.title}</h3>

            <p>

              {decision === "APPROVED"
                ? "Le dossier sera transmis au rectorat."
                : "Le dossier sera retourné à l'organisateur."}

            </p>

            <label htmlFor="n2-comment">

              {decision === "REJECTED"
                ? "Motif du refus *"
                : "Avis scientifique motivé *"}

            </label>

            <textarea
              id="n2-comment"
              value={comment}
              onChange={(e) =>
                setComment(e.target.value)
              }
              placeholder="Saisissez votre commentaire..."
              rows={5}
              maxLength={5000}
              disabled={saving}
            />

            {decision === "APPROVED" && <><label htmlFor="n2-resources">Ressources allouées *</label><textarea id="n2-resources" value={resources} onChange={e=>setResources(e.target.value)} rows={3} maxLength={5000} disabled={saving} placeholder="Salle, matériel, personnel ou Aucune" /></>}
            {error && (
              <div className="n2-error">
                {error}
              </div>
            )}

            <div className="n2-actions">

              <button
                className="n2-cancel"
                onClick={closeDecision}
                disabled={saving}
              >
                Annuler
              </button>

              <button
                className={
                  decision === "APPROVED"
                    ? "n2-approve"
                    : "n2-reject"
                }
                onClick={confirmDecision}
                disabled={
                  saving ||
                  (
                    !comment.trim() || (decision === "APPROVED" && !resources.trim())
                  )
                }
              >

                {saving
                  ? "Enregistrement..."
                  : "Confirmer"}

              </button>

            </div>

          </div>

        </div>

      )}

    </div>

  );
}

export default N2Validation;
