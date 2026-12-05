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
  Eye,
  ChevronUp,
  AlertTriangle,
} from "lucide-react";

import { getN3Events, decideN3Event } from "./api.js";
import DocumentUpload from "./DocumentUpload";
import OverlapWarning from "./OverlapWarning";
import "./M1.css";

function N3Validation() {
  const [events, setEvents] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [expandedId, setExpandedId] = useState(null);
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
    loadEvents();
  }, []);

  // Calculer le budget total demandé
  const totalBudget = events.reduce(
    (total, event) =>
      total + Number(event.estimated_budget || 0),
    0
  );

  function formatBudget(value) {
    if (value == null || value === "" || !Number.isFinite(Number(value))) return "Non renseigné";
    return Number(value).toLocaleString("fr-DZ") + " DA";
  }

  function formatDate(value) {
    if (!value || !Number.isFinite(Date.parse(value))) return "Non définie";

    return new Date(value).toLocaleDateString("fr-FR", {
      timeZone: "Africa/Algiers",
    });
  }

  function formatTimestamp(value) {
    if (!value || !Number.isFinite(Date.parse(value))) return "Non renseignée";
    return new Date(value).toLocaleString("fr-FR", { timeZone: "Africa/Algiers" });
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

    if (!comment.trim()) {
      setError(decision === "REJECTED" ? "Le motif du refus est obligatoire." : "L’avis motivé du rectorat est obligatoire.");
      return;
    }

    if (decision === "APPROVED") {
      if (!Array.isArray(selectedEvent.validation_route) || selectedEvent.validation_route.at(-1) !== "N3") {
        setError("Circuit de validation non configuré.");
        return;
      }
      if (
        !/^\d{1,12}(\.\d{1,2})?$/.test(String(budget).trim()) ||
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
        decision === "APPROVED" ? String(budget) : "",
        decision === "APPROVED" ? budgetCode.trim() : ""
      );

      // Retirer le dossier traité de la liste
      setEvents((previous) =>
        previous.filter(
          (event) => event.id !== selectedEvent.id
        )
      );

      setSuccess(response.message || "Décision enregistrée avec succès.");
      setExpandedId(null);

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
            Les manifestations transmises au rectorat
            apparaîtront ici automatiquement
            lors de l'actualisation.
          </p>
        </div>
      )}

      {/* Liste des manifestations */}
      <div className="n3-events">

        {!loading && events.map((event) => {
          const history = [...(event.validations || [])].sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at));
          const opinion = history.find(v => v.level === "N2" && v.decision === "APPROVED" && event.submitted_at && Date.parse(v.created_at) >= Date.parse(event.submitted_at));
          const route = Array.isArray(event.validation_route) ? event.validation_route : [];
          const direct = route.length === 1 && route[0] === "N3";
          const currentHistory = history.filter(v => event.submitted_at && Date.parse(v.created_at) >= Date.parse(event.submitted_at));
          const previousHistory = history.filter(v => !currentHistory.includes(v));
          const expanded = expandedId === event.id;
          const calendar = [["Ouverture des soumissions", event.submission_start], ["Clôture des soumissions", event.submission_deadline], ["Fin des évaluations", event.review_deadline], ["Notification aux auteurs", event.notification_date]];
          const hasCall = calendar.some(([, value]) => Boolean(value)) || Boolean(event.submission_instructions?.trim());
          return (
          <article
            className="n3-event-card"
            key={event.id}
          >

            <div className="n3-card-top">
              <span className="n3-badge">
                <CheckCircle size={15} />
                {direct ? "Circuit direct N3" : opinion ? "Acceptée N2" : "Circuit à vérifier"}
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

            {event.overlap?.has_conflict === true && (
              <div className="n2-smart-alert">
                <AlertTriangle size={18} />
                <div><strong>Chevauchement de manifestations</strong><p>Observation non bloquante · RG15</p></div>
              </div>
            )}

            <div className="n3-objectives">
              <h4>Objectifs scientifiques</h4>
              <p>{event.objectives}</p>
            </div>

            <div className="n3-objectives">
              <h4>Dernier avis N2</h4>
              {opinion ? <>
                <p><strong>{opinion.decision === "APPROVED" ? "Avis favorable" : "Refus"}</strong> — {formatTimestamp(opinion.created_at)}</p>
                <p>Validateur : {opinion.validator_name || "Non renseigné"}</p>
                <p>{opinion.comment || "Aucun commentaire"}</p>
                <h4>Ressources N2</h4>
                <p>{opinion.allocated_resources || "Non renseignées"}</p>
              </> : <p>{direct ? "Circuit direct : aucun avis N2 requis." : "Aucun avis N2 pour cette soumission : circuit à vérifier."}</p>}
            </div>
            <button type="button" className="n2-details-button" aria-expanded={expanded}
              onClick={() => setExpandedId(expanded ? null : event.id)}>
              {expanded ? <ChevronUp size={18} /> : <Eye size={18} />}
              {expanded ? "Masquer les détails" : "Examiner le dossier complet"}
            </button>
            {expanded && <div className="n2-expanded-details">
              <h4>Portée, format et circuit</h4>
              <p>Portée : {event.scope_label || event.scope || "Non renseignée"}</p>
              <p>Format : {event.format_label || event.format || "Non renseigné"}</p>
              <p>Circuit : {route.length ? route.join(" → ") : "Non configuré"}</p>
              <p>Délai minimal : {event.minimum_submission_days != null ? `${event.minimum_submission_days} jours` : "Non renseigné"}</p>
              <h4>Budget prévisionnel détaillé</h4>
              {Array.isArray(event.budget_items) && event.budget_items.length ? event.budget_items.map((item, index) => <div className="n2-theme-item" key={item.id ?? index}><strong>{item.label}</strong><p>{formatBudget(item.amount)}</p></div>) : <p>Aucun poste renseigné.</p>}
              <h4>Description</h4>
              <p>{event.description || "Aucune description complémentaire."}</p>
              <DocumentUpload eventId={event.id} readOnly={true} />
               {event.scope !== "LOCAL" && (
                 <OverlapWarning result={event.overlap ?? null} />
               )}
              <h4>Thématiques scientifiques</h4>
              {event.themes?.length ? event.themes.map(theme => (
                <div className="n2-theme-item" key={theme.id}>
                  <strong>{theme.name}</strong>
                  {theme.description && <p>{theme.description}</p>}
                </div>
              )) : <p>Aucune thématique renseignée.</p>}
              <h4>Calendrier scientifique</h4>
              {hasCall ? <>
                <div className="n2-calendar-grid">
                  {calendar.map(([label, value]) => <div className="n2-calendar-item" key={label}>
                    <small>{label}</small><p>{formatDate(value)}</p>
                  </div>)}
                </div>
                <h4>Instructions aux auteurs</h4>
                <p className="n2-author-instructions">{event.submission_instructions || "Non renseignées"}</p>
              </> : <p>Aucun appel à communications renseigné.</p>}
              <h4>Historique de la soumission actuelle</h4>
              {currentHistory.length ? currentHistory.map(item => <div className="n2-history-item" key={item.id}>
                <strong>{item.level} — {item.decision === "APPROVED" ? "Approuvé" : "Refusé"}</strong>
                <small>{formatTimestamp(item.created_at)}</small>
                <p>Validateur : {item.validator_name || "Non renseigné"}</p>
                <p>{item.comment || "Aucun commentaire"}</p>
                {item.allocated_resources && <p>Ressources : {item.allocated_resources}</p>}
                {item.allocated_budget != null && <p>Budget accordé : {formatBudget(item.allocated_budget)}</p>}
                {item.budget_code && <p>Code budgétaire : {item.budget_code}</p>}
              </div>) : <p>Aucune décision pour cette soumission.</p>}
              {previousHistory.length > 0 && <details><summary>Anciennes décisions ({previousHistory.length})</summary>{previousHistory.map(item => <div className="n2-history-item" key={item.id}><strong>{item.level} — {item.decision === "APPROVED" ? "Approuvé" : "Refusé"}</strong><small>{formatTimestamp(item.created_at)}</small><p>Validateur : {item.validator_name || "Non renseigné"}</p><p>{item.comment || "Aucun commentaire"}</p>{item.allocated_resources && <p>Ressources : {item.allocated_resources}</p>}{item.allocated_budget != null && <p>Budget accordé : {formatBudget(item.allocated_budget)}</p>}{item.budget_code && <p>Code budgétaire : {item.budget_code}</p>}</div>)}</details>}
            </div>}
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
          );
        })}

      </div>

      {/* Fenêtre de décision */}
      {selectedEvent && (
        <div className="n3-overlay">

          <div
            className="n3-modal"
            style={{ maxHeight: "90vh", overflowY: "auto" }}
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

            <DocumentUpload eventId={selectedEvent.id} readOnly={true} />
            {selectedEvent.scope !== "LOCAL" && (
              <OverlapWarning result={selectedEvent.overlap ?? null} />
            )}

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
                : "Avis motivé du rectorat *"}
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
                disabled={saving || !comment.trim()}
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