
import { useState, useEffect } from "react";
import {
  FileText,
  Wallet,
  CalendarDays,
  MapPin,
  CheckCircle,
  XCircle,
  RefreshCw,
  Building2,
} from "lucide-react";

import { getN3Events, decideN3Event } from "./api.js";
import "./M1.css";

function N3Validation() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [selectedEvent, setSelectedEvent] = useState(null);
  const [decision, setDecision] = useState("");
  const [comment, setComment] = useState("");
  const [budget, setBudget] = useState("");
  const [budgetCode, setBudgetCode] = useState("");

  // Charger les manifestations
  async function loadEvents() {
    setLoading(true);
    setError("");

    try {
      const data = await getN3Events();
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
      const data = await getN3Events();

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

  // Calculer le budget total demandé
  const totalBudget = events.reduce(
    (total, event) =>
      total + Number(event.estimated_budget || 0),
    0
  );

  function formatBudget(value) {
    return Number(value || 0).toLocaleString("fr-DZ") + " DA";
  }

  function formatDate(value) {
    if (!value) return "Non définie";

    return new Date(value).toLocaleDateString("fr-FR", {
      timeZone: "Africa/Algiers",
    });
  }

  // Ouvrir le formulaire de décision
  function openDecision(event, type) {
    setSelectedEvent(event);
    setDecision(type);
    setComment("");
    setBudget(event.estimated_budget ?? "");
    setBudgetCode("");
    setError("");
    setSuccess("");
  }

  // Fermer le formulaire
  function closeDecision() {
    if (saving) return;

    setSelectedEvent(null);
    setDecision("");
    setComment("");
    setBudget("");
    setBudgetCode("");
    setError("");
  }

  // Envoyer la décision à Django
  async function confirmDecision() {
    if (!selectedEvent || saving) return;

    setError("");

    if (decision === "REJECTED" && !comment.trim()) {
      setError("Le motif du refus est obligatoire.");
      return;
    }

    if (decision === "APPROVED") {
      if (
        String(budget).trim() === "" ||
        !Number.isFinite(Number(budget)) ||
        Number(budget) < 0
      ) {
        setError("Veuillez saisir un budget valide.");
        return;
      }

      if (!budgetCode.trim()) {
        setError("Le code budgétaire est obligatoire.");
        return;
      }
    }

    setSaving(true);

    try {
      const response = await decideN3Event(
        selectedEvent.id,
        decision,
        comment.trim(),
        String(budget),
        budgetCode.trim()
      );

      // Retirer le dossier traité de la liste
      setEvents((previous) =>
        previous.filter(
          (event) => event.id !== selectedEvent.id
        )
      );

      setSuccess(response.message);

      setSelectedEvent(null);
      setDecision("");
      setComment("");
      setBudget("");
      setBudgetCode("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="n3-page">

      {/* En-tête */}
      <div className="n3-header">
        <div>
          <span className="n3-level">
            Niveau N3 — Rectorat
          </span>

          <h1>Validation finale</h1>

          <p>
            Examinez les manifestations scientifiques,
            attribuez les ressources budgétaires et
            autorisez leur publication.
          </p>
        </div>

        <button
          className="n3-refresh"
          onClick={loadEvents}
          disabled={loading || saving}
        >
          <RefreshCw size={18} />
          Actualiser
        </button>
      </div>

      {/* Statistiques */}
      <div className="n3-stats">

        <div className="n3-stat-card">
          <div className="n3-stat-icon">
            <FileText size={24} />
          </div>

          <div>
            <p>Dossiers à examiner</p>
            <h2>{events.length}</h2>
          </div>
        </div>

        <div className="n3-stat-card">
          <div className="n3-stat-icon">
            <Wallet size={24} />
          </div>

          <div>
            <p>Budget total demandé</p>
            <h2>{formatBudget(totalBudget)}</h2>
          </div>
        </div>

      </div>

      {/* Messages */}
      {error && !selectedEvent && (
        <div className="n3-error">{error}</div>
      )}

      {success && (
        <div className="n3-success">
          <CheckCircle size={20} />
          {success}
        </div>
      )}

      <h2 className="n3-section-title">
        Manifestations à valider
      </h2>

      {loading && <p>Chargement des dossiers...</p>}

      {!loading && !error && events.length === 0 && (
        <div className="n3-empty">
          <FileText size={45} />
          <h3>Aucun dossier en attente</h3>
          <p>
            Les manifestations acceptées par N2
            apparaîtront ici automatiquement
            lors de l'actualisation.
          </p>
        </div>
      )}

      {/* Liste des manifestations */}
      <div className="n3-events">

        {events.map((event) => (
          <article
            className="n3-event-card"
            key={event.id}
          >

            <div className="n3-card-top">
              <span className="n3-badge">
                <CheckCircle size={15} />
                Acceptée N2
              </span>

              <span>
                {event.event_type_label}
              </span>
            </div>

            <h2>{event.title}</h2>

            <p>
              Organisateur : {event.organizer_name}
            </p>

            <div className="n3-details">

              <p>
                <Building2 size={17} />
                {event.institution_name}
              </p>

              <p>
                <CalendarDays size={17} />
                {formatDate(event.start_date)}
                {" — "}
                {formatDate(event.end_date)}
              </p>

              <p>
                <MapPin size={17} />
                {event.location}
              </p>

            </div>

            <div className="n3-objectives">
              <h4>Objectifs scientifiques</h4>
              <p>{event.objectives}</p>
            </div>

            <div className="n3-objectives"><h4>Avis N2</h4><p>{event.validations?.find(v=>v.level === "N2")?.comment || "Non renseigné"}</p><h4>Ressources N2</h4><p>{event.validations?.find(v=>v.level === "N2")?.allocated_resources || "Non renseignées"}</p></div>
            <div className="n3-budget-box">
              <Wallet size={25} />

              <div>
                <span>Budget demandé</span>
                <h2>
                  {formatBudget(event.estimated_budget)}
                </h2>
              </div>
            </div>

            <div className="n3-actions">

              <button
                className="n3-approve"
                disabled={saving}
                onClick={() =>
                  openDecision(event, "APPROVED")
                }
              >
                <CheckCircle size={18} />
                Valider et publier
              </button>

              <button
                className="n3-reject"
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

      {/* Fenêtre de décision */}
      {selectedEvent && (
        <div className="n3-overlay">

          <div
            className="n3-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="n3-modal-title"
          >

            <h2 id="n3-modal-title">
              {decision === "APPROVED"
                ? "Validation finale"
                : "Refuser la manifestation"}
            </h2>

            <p>{selectedEvent.title}</p>

            {decision === "APPROVED" && (
              <>

                <div className="n3-budget-box">
                  <Wallet size={22} />
                  <div>
                    <span>Budget demandé</span>
                    <h3>
                      {formatBudget(
                        selectedEvent.estimated_budget
                      )}
                    </h3>
                  </div>
                </div>

                <label htmlFor="n3-budget">
                  Budget accordé (DA) *
                </label>

                <input
                  id="n3-budget"
                  type="number"
                  min="0"
                  step="0.01"
                  value={budget}
                  disabled={saving}
                  onChange={(e) =>
                    setBudget(e.target.value)
                  }
                  placeholder="Ex : 45000"
                />

                <label htmlFor="n3-budget-code">
                  Code budgétaire *
                </label>

                <input
                  id="n3-budget-code"
                  type="text"
                  value={budgetCode}
                  maxLength={100}
                  disabled={saving}
                  onChange={(e) =>
                    setBudgetCode(e.target.value)
                  }
                  placeholder="Ex : BUD-2026-001"
                />

              </>
            )}

            <label htmlFor="n3-comment">
              {decision === "REJECTED"
                ? "Motif du refus *"
                : "Commentaire du rectorat"}
            </label>

            <textarea
              id="n3-comment"
              rows={4}
              value={comment}
              maxLength={5000}
              disabled={saving}
              onChange={(e) =>
                setComment(e.target.value)
              }
              placeholder="Saisissez votre commentaire..."
            />

            {error && (
              <div className="n3-error">{error}</div>
            )}

            <div className="n3-notice">
              {decision === "APPROVED"
                ? "Cette décision autorisera la publication de la manifestation."
                : "Le dossier sera retourné à l'organisateur avec le motif du refus."}
            </div>

            <div className="n3-actions">

              <button
                className="n3-cancel"
                onClick={closeDecision}
                disabled={saving}
              >
                Annuler
              </button>

              <button
                className={
                  decision === "APPROVED"
                    ? "n3-approve"
                    : "n3-reject"
                }
                onClick={confirmDecision}
                disabled={saving}
              >
                {saving
                  ? "Enregistrement..."
                  : decision === "APPROVED"
                  ? "Confirmer la publication"
                  : "Confirmer le refus"}
              </button>

            </div>

          </div>

        </div>
      )}

    </div>
  );
}

export default N3Validation;
