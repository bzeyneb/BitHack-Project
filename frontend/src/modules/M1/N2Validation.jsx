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
  Search,
  Wallet,
  AlertTriangle,
  Eye,
  ChevronUp,
  ClipboardCheck,
  BookOpen,
  Info,
  ArrowRight
} from "lucide-react";

import {
  getN2Events,
  decideN2Event
} from "./api.js";

import DocumentUpload from "./DocumentUpload";
import OverlapWarning from "./OverlapWarning";
import "./M1.css";

// ==========================================
// FONCTIONS UTILITAIRES
// ==========================================

function formatDate(date) {

  if (!date || !Number.isFinite(Date.parse(date))) return "Non renseignée";

  return new Date(date).toLocaleDateString("fr-FR", {
    timeZone: "Africa/Algiers"
  });

}

const calendarFields = [
  ["Ouverture des soumissions", "submission_start"],
  ["Clôture des soumissions", "submission_deadline"],
  ["Fin des évaluations", "review_deadline"],
  ["Notification des auteurs", "notification_date"]
];

function hasCall(event) {
  return calendarFields.some(([, key]) => Boolean(event[key])) ||
    Boolean(event.submission_instructions?.trim());
}

function formatDateTime(value) {
  if (!value || !Number.isFinite(Date.parse(value))) return "Non renseignée";
  return new Date(value).toLocaleString("fr-FR", {
    timeZone: "Africa/Algiers"
  });
}

function formatMoney(value) {

  if (
    value === null ||
    value === undefined ||
    value === ""
  ) return "Non renseigné";

  return Number(value).toLocaleString("fr-FR", {
    maximumFractionDigits: 2
  }) + " DA";

}

function getWaitingDays(event) {

  if (!event.submitted_at) return null;

  const timestamp = new Date(
    event.submitted_at
  ).getTime();

  if (!Number.isFinite(timestamp)) return null;

  return Math.max(
    0,
    Math.floor(
      (Date.now() - timestamp) / 86400000
    )
  );

}

// ==========================================
// ANALYSE DE COMPLETUDE
// ==========================================

function analyzeEvent(event) {

  const hasText = value =>
    typeof value === "string" &&
    value.trim().length > 0;

  const validDates = Boolean(
    event.start_date &&
    event.end_date &&
    new Date(event.end_date) >=
      new Date(event.start_date)
  );

  const validBudget = Boolean(
    event.estimated_budget !== null &&
    event.estimated_budget !== undefined &&
    event.estimated_budget !== "" &&
    Number.isFinite(
      Number(event.estimated_budget)
    ) &&
    Number(event.estimated_budget) >= 0
  );

  const checks = [
    {
      label: "Titre de la manifestation",
      valid: hasText(event.title)
    },
    {
      label: "Type de manifestation",
      valid: hasText(event.event_type)
    },
    {
      label: "Organisateur identifié",
      valid: hasText(event.organizer_name)
    },
    {
      label: "Institution identifiée",
      valid: hasText(event.institution_name)
    },
    {
      label: "Dates cohérentes",
      valid: validDates
    },
    {
      label: "Lieu renseigné",
      valid: hasText(event.location)
    },
    {
      label: "Objectifs scientifiques",
      valid: hasText(event.objectives)
    },
    {
      label: "Budget prévisionnel valide",
      valid: validBudget
    }
  ];

  const themes = Array.isArray(event.themes) ? event.themes : [];
  if (hasCall(event) || themes.length > 0) {
    const names = themes.map(theme => String(theme.name || "").trim().toLowerCase());
    checks.push({
      label: "Thématiques scientifiques valides",
      valid: names.length > 0 && names.every(Boolean) && new Set(names).size === names.length
    });
  }
  if (hasCall(event)) {
    const dates = calendarFields.map(([, key]) => event[key] ? Date.parse(event[key]) : NaN);
    checks.push(...calendarFields.map(([label], index) => ({
      label, valid: Number.isFinite(dates[index])
    })), {
      label: "Calendrier scientifique cohérent",
      valid: dates.every(Number.isFinite) &&
        dates.every((date, index) => index === 0 || date >= dates[index - 1]) &&
        dates.every(date => date < Date.parse(event.start_date))
    }, {
      label: "Instructions aux auteurs",
      valid: hasText(event.submission_instructions)
    });
  }

  const completed = checks.filter(
    item => item.valid
  ).length;

  const score = Math.round(
    completed / checks.length * 100
  );

  return {
    checks,
    completed,
    score,
    missing: checks.filter(
      item => !item.valid
    )
  };

}

// ==========================================
// COMPOSANT PRINCIPAL
// ==========================================

function N2Validation() {

  const [events, setEvents] = useState([]);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [decisionError, setDecisionError] =
    useState("");

  const [search, setSearch] = useState("");
  const [sort, setSort] = useState("oldest");

  const [expandedId, setExpandedId] =
    useState(null);

  const [selectedEvent, setSelectedEvent] =
    useState(null);

  const [decision, setDecision] = useState("");
  const [comment, setComment] = useState("");
  const [resources, setResources] = useState("");
  const [allocatedBudget, setAllocatedBudget] = useState("");
  const [budgetCode, setBudgetCode] = useState("");
  const route = selectedEvent?.validation_route;
  const finalN2 = Array.isArray(route) && route.at(-1) === "N2";
  const intermediateN2 = Array.isArray(route) && route.at(-1) === "N3" && route.includes("N2");
  const validBudget = /^\d{1,12}(\.\d{1,2})?$/.test(allocatedBudget.trim());

  const [reviewChecks, setReviewChecks] =
    useState({
      scientific: false,
      planning: false,
      resources: false
    });

  // ========================================
  // CHARGEMENT
  // ========================================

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

    loadEvents();

  }, []);

  // ========================================
  // STATISTIQUES
  // ========================================

  const totalBudget = events.reduce(
    (total, event) =>
      total + (
        Number(event.estimated_budget) || 0
      ),
    0
  );

  const waitingDays = events
    .map(getWaitingDays)
    .filter(value => value !== null);

  const averageWaiting = waitingDays.length
    ? (
        waitingDays.reduce(
          (total, days) => total + days,
          0
        ) / waitingDays.length
      ).toFixed(1)
    : "—";

  const completeEvents = events.filter(
    event => analyzeEvent(event).score === 100
  ).length;

  // ========================================
  // RECHERCHE ET TRI
  // ========================================

  const query = search.trim().toLowerCase();

  const filteredEvents = events
    .filter(event => {

      const content = [
        event.title,
        event.organizer_name,
        event.institution_name,
        event.event_type_label,
        event.location
      ].join(" ").toLowerCase();

      return content.includes(query);

    })
    .sort((a, b) => {

      const dateA = new Date(
        a.submitted_at || a.created_at || 0
      ).getTime();

      const dateB = new Date(
        b.submitted_at || b.created_at || 0
      ).getTime();

      if (sort === "budget-high") {

        return Number(b.estimated_budget || 0) -
          Number(a.estimated_budget || 0);

      }

      if (sort === "budget-low") {

        return Number(a.estimated_budget || 0) -
          Number(b.estimated_budget || 0);

      }

      if (sort === "newest") {

        return dateB - dateA;

      }

      return dateA - dateB;

    });

  // ========================================
  // OUVRIR UNE DECISION
  // ========================================

  function openDecision(event, type) {

    setSelectedEvent(event);
    setAllocatedBudget("");
    setBudgetCode("");
    setDecision(type);
    setComment("");
    setResources("");
    setDecisionError("");
    setSuccess("");

    setReviewChecks({
      scientific: false,
      planning: false,
      resources: false
    });

  }

  function closeDecision() {

    if (saving) return;

    setSelectedEvent(null);
    setDecision("");
    setComment("");
    setResources("");
    setDecisionError("");

  }

  function toggleReviewCheck(name) {

    setReviewChecks(previous => ({
      ...previous,
      [name]: !previous[name]
    }));

  }

  const reviewComplete = Object.values(
    reviewChecks
  ).every(Boolean);

  const canConfirm = Boolean(
    comment.trim() &&
    (
      decision === "REJECTED" ||
      (
        decision === "APPROVED" &&
        resources.trim() &&
        reviewComplete &&
        (intermediateN2 || (finalN2 && validBudget && budgetCode.trim()))
      )
    )
  );

  // ========================================
  // CONFIRMER UNE DECISION
  // ========================================

  async function confirmDecision() {

    if (!selectedEvent || saving) return;

    if (!canConfirm) {

      setDecisionError(
        "Complétez les informations requises avant de confirmer."
      );

      return;

    }

    setSaving(true);
    setDecisionError("");
    setSuccess("");

    try {

      const result = await decideN2Event(
        selectedEvent.id,
        decision,
        comment.trim(),
        resources.trim(),
        finalN2 && decision === "APPROVED" ? allocatedBudget.trim() : "",
        finalN2 && decision === "APPROVED" ? budgetCode.trim() : ""
      );

      setEvents(previous =>
        previous.filter(
          event => event.id !== selectedEvent.id
        )
      );

      setSuccess(
        result?.message ||
        "Décision enregistrée avec succès."
      );

      setSelectedEvent(null);
      setDecision("");
      setComment("");
      setResources("");

    } catch (err) {

      setDecisionError(err.message);

    } finally {

      setSaving(false);

    }

  }

  // ========================================
  // INTERFACE
  // ========================================

  return (

    <div className="n2-container">

      {/* EN-TETE */}

      <div className="n2-header">

        <div>

          <span className="n2-label">
            <Building2 size={16} />
            Niveau N2 — Faculté
          </span>

          <h1>Espace de validation</h1>

          <p>
            Analysez les dossiers scientifiques,
            vérifiez leur faisabilité et prenez
            une décision motivée.
          </p>

        </div>

        <button
          type="button"
          className="n2-refresh"
          onClick={loadEvents}
          disabled={loading || saving}
        >
          <RefreshCw size={18} />
          Actualiser
        </button>

      </div>

      {/* STATISTIQUES */}

      <div className="n2-stats n2-smart-stats">

        <div className="n2-stat-card">

          <FileText size={25} />

          <div>
            <p>Dossiers en attente</p>
            <h2>{loading ? "—" : events.length}</h2>
          </div>

        </div>

        <div className="n2-stat-card">

          <Wallet size={25} />

          <div>
            <p>Budget total demandé</p>
            <h2>
              {loading ? "—" : formatMoney(totalBudget)}
            </h2>
          </div>

        </div>

        <div className="n2-stat-card">

          <Clock size={25} />

          <div>
            <p>Attente moyenne</p>
            <h2>
              {loading ? "—" : averageWaiting}
              {" "}j
            </h2>
          </div>

        </div>

        <div className="n2-stat-card">

          <ClipboardCheck size={25} />

          <div>
            <p>Dossiers complets</p>
            <h2>
              {loading
                ? "—"
                : `${completeEvents}/${events.length}`}
            </h2>
          </div>

        </div>

      </div>

      {/* INFORMATION */}

      <div className="n2-analysis-notice">

        <Info size={22} />

        <div>

          <strong>Aide à la décision</strong>

          <p>
            La complétude est calculée à partir
            des informations du dossier.
            Elle ne remplace pas votre appréciation
            scientifique ni la vérification
            des ressources disponibles.
          </p>

        </div>

      </div>

      {/* MESSAGES */}

      {error && (

        <div className="n2-error" role="alert">
          {error}
        </div>

      )}

      {success && (

        <div className="n2-success" role="status">
          <CheckCircle size={20} />
          {success}
        </div>

      )}

      {/* RECHERCHE */}

      <div className="n2-smart-toolbar">

        <div>

          <h2 className="n2-section-title">
            Manifestations à examiner
          </h2>

          <small>
            {filteredEvents.length} dossier(s)
            affiché(s)
          </small>

        </div>

        <div className="n2-smart-filters">

          <div className="n2-search-box">

            <Search size={18} />

            <input
              value={search}
              onChange={e =>
                setSearch(e.target.value)
              }
              placeholder="Rechercher un dossier..."
              aria-label="Rechercher un dossier"
            />

          </div>

          <select
            value={sort}
            onChange={e =>
              setSort(e.target.value)
            }
            aria-label="Trier les dossiers"
          >

            <option value="oldest">
              Plus anciens
            </option>

            <option value="newest">
              Plus récents
            </option>

            <option value="budget-high">
              Budget décroissant
            </option>

            <option value="budget-low">
              Budget croissant
            </option>

          </select>

        </div>

      </div>

      {/* CHARGEMENT */}

      {loading && (
        <p>Chargement des manifestations...</p>
      )}

      {/* LISTE VIDE */}

      {!loading &&
        !error &&
        filteredEvents.length === 0 && (

        <div className="n2-empty">

          <CheckCircle size={45} />

          <h3>
            {events.length === 0
              ? "Aucun dossier en attente"
              : "Aucun résultat"}
          </h3>

          <p>
            {events.length === 0
              ? "Aucun dossier ne nécessite actuellement votre décision."
              : "Essayez une autre recherche."}
          </p>

        </div>

      )}

      {/* CARTES DES MANIFESTATIONS */}

      {!loading && (

        <div className="n2-event-grid">

          {filteredEvents.map(event => {

            const analysis = analyzeEvent(event);

            const days = getWaitingDays(event);

            const expanded =
              expandedId === event.id;

            return (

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
                  Organisateur :
                  {" "}{event.organizer_name}
                </p>

                <p>
                  Institution :
                  {" "}{event.institution_name}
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

                <div className="n2-event-info">

                  <Clock size={17} />

                  {days === null
                    ? "Date de soumission non renseignée"
                    : `En attente depuis ${days} jour(s)`}

                </div>

                {event.overlap?.has_conflict === true && (
                  <div className="n2-smart-alert">
                    <AlertTriangle size={18} />
                    <div><strong>Chevauchement de manifestations</strong><p>Observation non bloquante · RG15</p></div>
                  </div>
                )}

                {/* COMPLETUDE */}

                <div className="n2-completion">

                  <div className="n2-completion-header">

                    <span>Complétude du dossier</span>

                    <strong>
                      {analysis.score} %
                    </strong>

                  </div>

                  <div
                    className="n2-completion-track"
                    role="progressbar"
                    aria-label="Complétude du dossier"
                    aria-valuemin={0}
                    aria-valuemax={100}
                    aria-valuenow={analysis.score}
                  >

                    <div
                      className={
                        analysis.score === 100
                          ? "n2-completion-fill complete"
                          : "n2-completion-fill"
                      }
                      style={{
                        width: `${analysis.score}%`
                      }}
                    />

                  </div>

                  <small>
                    {analysis.completed}/
                    {analysis.checks.length}
                    {" "}critères renseignés
                  </small>

                </div>

                {analysis.missing.length > 0 && (

                  <div className="n2-smart-alert">

                    <AlertTriangle size={18} />

                    <div>

                      <strong>
                        Informations à vérifier
                      </strong>

                      {analysis.missing.map(item => (

                        <p key={item.label}>
                          {item.label}
                        </p>

                      ))}

                    </div>

                  </div>

                )}

                {/* OBJECTIFS */}

                <div className="n2-objectives">

                  <h4>Objectifs scientifiques</h4>

                  <p>
                    {event.objectives ||
                      "Non renseignés"}
                  </p>

                </div>

                {/* BUDGET */}

                <div className="n2-budget">

                  <span>Budget estimé</span>

                  <strong>
                    {formatMoney(
                      event.estimated_budget
                    )}
                  </strong>

                </div>

                {/* DETAILS */}

                <button
                  type="button"
                  className="n2-details-button"
                  aria-expanded={expanded}
                  onClick={() =>
                    setExpandedId(
                      expanded ? null : event.id
                    )
                  }
                >

                  {expanded
                    ? <ChevronUp size={18} />
                    : <Eye size={18} />}

                  {expanded
                    ? "Masquer les détails"
                    : "Examiner le dossier complet"}

                </button>

                {expanded && (

                  <div className="n2-expanded-details">

                    <h4>
                      <ClipboardCheck size={18} />
                      Analyse du dossier
                    </h4>

                    {analysis.checks.map(item => (

                      <div
                        className="n2-analysis-check"
                        key={item.label}
                      >

                        {item.valid
                          ? <CheckCircle
                              size={17}
                              color="#16a34a"
                            />
                          : <AlertTriangle
                              size={17}
                              color="#d97706"
                            />}

                        <span>{item.label}</span>

                      </div>

                    ))}

                    <h4><Info size={18} /> Portée, format et circuit</h4>
                    <p>Portée : {event.scope_label || event.scope || "Non renseignée"}</p>
                    <p>Format : {event.format_label || event.format || "Non renseigné"}</p>
                    <p>Circuit : {Array.isArray(event.validation_route) && event.validation_route.length ? event.validation_route.join(" → ") : "Non configuré"}</p>
                    <h4><Wallet size={18} /> Budget prévisionnel détaillé</h4>
                    {Array.isArray(event.budget_items) && event.budget_items.length ? event.budget_items.map((item, index) => (
                      <div className="n2-theme-item" key={item.id ?? index}>
                        <strong>{item.label}</strong><p>{formatMoney(item.amount)}</p>
                      </div>
                    )) : <p>Aucun poste renseigné.</p>}
                    <h4>
                      <FileText size={18} />
                      Description
                    </h4>

                    <p>
                      {event.description ||
                        "Aucune description complémentaire."}
                    </p>

                    <DocumentUpload eventId={event.id} readOnly={true} />

                    {event.scope !== "LOCAL" && (
                      <OverlapWarning result={event.overlap ?? null} />
                    )}

                    <h4>
                      <BookOpen size={18} />
                      Thématiques scientifiques
                    </h4>

                    {Array.isArray(event.themes) &&
                      event.themes.length > 0
                      ? event.themes.map(theme => (

                        <div
                          className="n2-theme-item"
                          key={theme.id}
                        >

                          <strong>{theme.name}</strong>

                          {theme.description && (
                            <p>{theme.description}</p>
                          )}

                        </div>

                      ))
                      : <p>
                          Aucune thématique renseignée.
                        </p>}

                    <h4>
                      <CalendarDays size={18} />
                      Appel à communications
                    </h4>

                    {hasCall(event) ? (
                      <>
                        <div className="n2-calendar-grid">
                          {calendarFields.map(([label, key]) => (
                            <div className="n2-calendar-item" key={key}>
                              <CalendarDays size={19} />
                              <div>
                                <small>{label}</small>
                                <strong>{formatDate(event[key])}</strong>
                              </div>
                            </div>
                          ))}
                        </div>
                        <h4>
                          <FileText size={18} />
                          Instructions aux auteurs
                        </h4>
                        <div className="n2-author-instructions">
                          {event.submission_instructions || "Aucune instruction renseignée."}
                        </div>
                      </>
                    ) : (
                      <p>Aucun appel à communications prévu.</p>
                    )}

                    <h4>
                      <Clock size={18} />
                      Historique des validations
                    </h4>

                    {Array.isArray(event.validations) &&
                      event.validations.length > 0
                      ? event.validations.map(item => (

                        <div
                          className="n2-history-item"
                          key={item.id}
                        >

                          <strong>

                            {item.level}
                            {" — "}
                            {item.decision === "APPROVED"
                              ? "Approuvé"
                              : "Refusé"}

                          </strong>

                          <small>
                            {formatDateTime(item.created_at)}
                          </small>

                          {item.validator_name && (
                            <p>
                              Validateur :
                              {" "}{item.validator_name}
                            </p>
                          )}

                          <p>
                            {item.comment ||
                              "Aucun commentaire"}
                          </p>

                          {item.allocated_resources && (
                            <p>
                              Ressources :
                              {" "}{item.allocated_resources}
                            </p>
                          )}

                        </div>

                      ))
                      : <p>
                          Aucune décision précédente.
                        </p>}

                  </div>

                )}

                {/* DECISIONS */}

                <div className="n2-actions">

                  <button
                    type="button"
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
                    type="button"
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

            );

          })}

        </div>

      )}

      {/* MODAL DE DECISION */}

      {selectedEvent && (

        <div className="n2-modal-overlay">

          <div
            className="n2-modal n2-smart-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="n2-modal-title"
          >

            <h2 id="n2-modal-title">

              {decision === "APPROVED"
                ? (finalN2 ? "Validation finale de la faculté" : "Avis favorable de la faculté")
                : "Refus de la manifestation"}

            </h2>

            <h3>{selectedEvent.title}</h3>

            <DocumentUpload eventId={selectedEvent.id} readOnly={true} />

            {selectedEvent.scope !== "LOCAL" && (
              <OverlapWarning result={selectedEvent.overlap ?? null} />
            )}

            <div className="n2-decision-summary">

              <span>Budget demandé</span>

              <strong>
                {formatMoney(
                  selectedEvent.estimated_budget
                )}
              </strong>

            </div>

            {decision === "APPROVED" && (

              <div className="n2-review-checklist">

                <h4>
                  <ClipboardCheck size={20} />
                  Vérifications avant approbation
                </h4>

                <label>

                  <input
                    type="checkbox"
                    checked={reviewChecks.scientific}
                    disabled={saving}
                    onChange={() =>
                      toggleReviewCheck("scientific")
                    }
                  />

                  J'ai examiné l'intérêt scientifique.

                </label>

                <label>

                  <input
                    type="checkbox"
                    checked={reviewChecks.planning}
                    disabled={saving}
                    onChange={() =>
                      toggleReviewCheck("planning")
                    }
                  />

                  J'ai vérifié la faisabilité
                  du calendrier et du lieu.

                </label>

                <label>

                  <input
                    type="checkbox"
                    checked={reviewChecks.resources}
                    disabled={saving}
                    onChange={() =>
                      toggleReviewCheck("resources")
                    }
                  />

                  J'ai examiné les ressources
                  disponibles.

                </label>

              </div>

            )}

            <label htmlFor="n2-comment">

              {decision === "REJECTED"
                ? "Motif du refus *"
                : "Avis scientifique motivé *"}

            </label>

            <textarea
              id="n2-comment"
              value={comment}
              onChange={e =>
                setComment(e.target.value)
              }
              placeholder={
                decision === "APPROVED"
                  ? "Expliquez l'intérêt scientifique et la pertinence du dossier..."
                  : "Expliquez précisément les corrections nécessaires..."
              }
              rows={5}
              maxLength={5000}
              disabled={saving}
            />

            <small className="n2-character-count">
              {comment.length}/5000 caractères
            </small>

            {decision === "APPROVED" && (

              <>

                <label htmlFor="n2-resources">
                  Ressources allouées *
                </label>

                <textarea
                  id="n2-resources"
                  value={resources}
                  onChange={e =>
                    setResources(e.target.value)
                  }
                  rows={3}
                  maxLength={5000}
                  disabled={saving}
                  placeholder="Salle, matériel, personnel ou Aucune"
                />

                <small className="n2-character-count">
                  {resources.length}/5000 caractères
                </small>

              </>

            )}

            {decision === "APPROVED" && finalN2 && (
              <div className="n2-review-checklist">
                <h4><Wallet size={20} /> Attribution budgétaire finale</h4>
                <label htmlFor="n2-budget-final">Budget accordé (DA) *</label>
                <input id="n2-budget-final" type="text" inputMode="decimal" value={allocatedBudget}
                  onChange={e => setAllocatedBudget(e.target.value)} disabled={saving} maxLength={15} />
                <label htmlFor="n2-budget-code">Code budgétaire *</label>
                <input id="n2-budget-code" value={budgetCode} onChange={e => setBudgetCode(e.target.value)}
                  maxLength={100} disabled={saving} />
                {allocatedBudget && !validBudget && <p>Montant positif ou nul, deux décimales maximum (point décimal).</p>}
              </div>
            )}
            {decision === "APPROVED" && !finalN2 && !intermediateN2 && (
              <div className="n2-error" role="alert">Circuit de validation non configuré. Approbation impossible.</div>
            )}
            {/* DESTINATION DU DOSSIER */}

            <div className="n2-next-step">

              <ArrowRight size={22} />

              <div>

                <strong>
                  {decision === "APPROVED"
                    ? (finalN2 ? "Validation finale et publication" : intermediateN2 ? "Transmission au rectorat N3" : "Circuit non configuré")
                    : "Retour à l'organisateur"}
                </strong>

                <p>
                  {decision === "APPROVED"
                    ? (finalN2 ? "La faculté attribue le budget et le code budgétaire. La manifestation sera publiée après approbation." : intermediateN2 ? "Le rectorat prendra la décision finale et déterminera le budget alloué." : "Vérifiez le circuit avant toute approbation.")
                    : "L'organisateur pourra consulter le motif, corriger son dossier et le soumettre à nouveau."}
                </p>

              </div>

            </div>

            {decisionError && (

              <div className="n2-error" role="alert">
                {decisionError}
              </div>

            )}

            <div className="n2-actions">

              <button
                type="button"
                className="n2-cancel"
                onClick={closeDecision}
                disabled={saving}
              >

                Annuler

              </button>

              <button
                type="button"
                className={
                  decision === "APPROVED"
                    ? "n2-approve"
                    : "n2-reject"
                }
                onClick={confirmDecision}
                disabled={saving || !canConfirm}
              >

                {saving
                  ? "Enregistrement..."
                  : decision === "APPROVED"
                    ? (finalN2 ? "Valider et publier" : "Valider et transmettre")
                    : "Confirmer le refus"}

              </button>

            </div>

          </div>

        </div>

      )}

    </div>

  );

}

export default N2Validation;