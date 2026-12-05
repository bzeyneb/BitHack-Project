import { useState } from "react";

import {
  CalendarDays,
  Search,
  Wallet,
  MapPin,
  UserRound,
  Trash2,
  Pencil,
  Globe,
  BookOpen,
  FileText,
  Eye,
  X
} from "lucide-react";

import DocumentUpload from "./DocumentUpload";
import "./M1.css";

function EventList({
  events = [],
  onSelectEvent,
  onEditEvent,
  onDeleteEvent,
  deletingId = null,
  saving = false
}) {

  const [search, setSearch] = useState("");

  const [filter, setFilter] = useState("Tous");

  const [selectedId, setSelectedId] = useState(null);

  // ==========================================
  // RECHERCHE ET FILTRAGE
  // ==========================================

  const filteredEvents = events.filter(event => {

    const query = search.trim().toLowerCase();

    const matchSearch = [
      event.title,
      event.type,
      event.location,
      event.organizer,
      event.institution,
      event.scopeLabel,
      event.formatLabel
    ].some(value =>
      (value || "").toLowerCase().includes(query)
    );

    const matchStatus =
      filter === "Tous" ||
      event.status === filter;

    return matchSearch && matchStatus;
  });

  // ==========================================
  // COULEURS DES STATUTS
  // ==========================================

  function getStatusClass(status) {

    if (status === "Validé")
      return "validated";

    if (["En attente N1", "En attente N4", "En attente N2"].includes(status))
      return "pending-n2";

    if (status === "En attente N3")
      return "pending-n3";

    if (status.startsWith("Refusé"))
      return "refused";

    if (status === "Terminé")
      return "validated";

    if (status === "Annulé")
      return "refused";

    return "draft";
  }

  // ==========================================
  // FORMATER LES DATES
  // ==========================================

  function formatDate(date) {

    if (!date) return "Non renseignée";

    const value = /^\d{4}-\d{2}-\d{2}$/.test(date)
      ? new Date(date + "T00:00:00+01:00")
      : new Date(date);

    if (Number.isNaN(value.getTime())) {
      return "Date invalide";
    }

    return value.toLocaleDateString("fr-FR", {
      timeZone: "Africa/Algiers"
    });
  }

  // ==========================================
  // FORMATER LE BUDGET
  // ==========================================

  function formatBudget(value) {

    return Number(value || 0)
      .toLocaleString("fr-FR") + " DA";
  }

  // ==========================================
  // AFFICHER LES DETAILS
  // ==========================================

  function showDetails(eventId) {

    const nextId =
      selectedId === eventId ? null : eventId;

    setSelectedId(nextId);

    if (nextId !== null) {
      onSelectEvent?.(nextId);
    }
  }

  // ==========================================
  // SUPPRIMER UNE MANIFESTATION
  // ==========================================

  async function handleDelete(event) {

    if (saving || !event.canDelete) return;

    const deleted = await onDeleteEvent?.(event);

    if (deleted) {

      setSelectedId(previous =>
        previous === event.id ? null : previous
      );
    }
  }

  // ==========================================
  // AFFICHAGE
  // ==========================================

  return (

    <section className="m1-events">

      <h2>Mes manifestations</h2>

      <p>
        Gérez, modifiez et suivez vos manifestations scientifiques.
      </p>

      {/* RECHERCHE ET FILTRES */}

      <div className="m1-event-filters">

        <div className="m1-search">

          <Search size={20} />

          <input
            type="text"
            placeholder="Rechercher une manifestation..."
            value={search}
            onChange={e => setSearch(e.target.value)}
            aria-label="Rechercher une manifestation"
          />

        </div>

        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
          aria-label="Filtrer par statut"
        >

          <option value="Tous">
            Tous les statuts
          </option>

          <option>Brouillon</option>
          <option>En attente N1</option>
          <option>En attente N4</option>
          <option>En attente N2</option>
          <option>En attente N3</option>
          <option>Validé</option>
          <option>Refusé N1</option>
          <option>Refusé N4</option>
          <option>Refusé N2</option>
          <option>Refusé N3</option>
          <option>Terminé</option>
          <option>Annulé</option>

        </select>

      </div>

      <p>
        {filteredEvents.length} manifestation(s)
      </p>

      {/* LISTE DES MANIFESTATIONS */}

      <div className="m1-event-list">

        {filteredEvents.map(event => {

          const isEditable = event.rawStatus === "DRAFT";

          const isDeleting =
            deletingId === event.id;

          const isExpanded =
            selectedId === event.id;

          return (

            <div
              className={`m1-event-card ${
                isDeleting ? "m1-event-deleting" : ""
              }`}
              key={event.id}
            >

              {/* EN-TETE */}

              <div className="m1-event-top">

                <div className="m1-event-icon">

                  <CalendarDays size={28} />

                </div>

                <div className="m1-event-info">

                  <h3>{event.title}</h3>

                  <p>{event.type}</p>

                </div>

                <span
                  className={`m1-status ${
                    getStatusClass(event.status)
                  }`}
                >

                  {event.status}

                </span>

              </div>

              {/* INFORMATIONS PRINCIPALES */}

              <div className="m1-event-bottom">

                <div className="m1-event-date">

                  <CalendarDays size={17} />

                  {formatDate(event.startDate)}

                </div>

                <div className="m1-event-budget">

                  <Wallet size={17} />

                  {formatBudget(event.budget)}

                </div>

              </div>

              {/* ACTIONS */}

              <div className="m1-event-actions">

                <button
                  type="button"
                  className="m1-details-btn"
                  onClick={() => showDetails(event.id)}
                  aria-expanded={isExpanded}
                  disabled={isDeleting}
                >

                  {isExpanded
                    ? <X size={17} />
                    : <Eye size={17} />}

                  {isExpanded
                    ? "Fermer"
                    : "Voir détails"}

                </button>

                {/* MODIFIER OU CORRIGER */}

                {isEditable && (

                  <button
                    type="button"
                    className="m1-event-edit-btn"
                    onClick={() => onEditEvent?.(event)}
                    disabled={saving}
                  >

                    <Pencil size={17} />

                    {event.status.startsWith("Refusé")
                      ? "Corriger le dossier"
                      : "Modifier / soumettre"}

                  </button>

                )}

                {/* SUPPRIMER UN BROUILLON */}

                {event.canDelete && (

                  <button
                    type="button"
                    className="m1-event-delete-btn"
                    onClick={() => handleDelete(event)}
                    disabled={saving}
                    title="Supprimer définitivement ce brouillon"
                  >

                    <Trash2 size={17} />

                    {isDeleting
                      ? "Suppression..."
                      : "Supprimer"}

                  </button>

                )}

                {/* PAGE PUBLIQUE M2 */}

                {event.rawStatus === "PUBLISHED" &&
                  event.slug && (

                  <a
                    className="m1-event-public-btn"
                    href={`/?publicEvent=${encodeURIComponent(event.slug)}`}
                    target="_blank"
                    rel="noopener noreferrer"
                  >

                    <Globe size={17} />

                    Page publique

                  </a>

                )}

              </div>

              {/* INFORMATIONS DETAILLEES */}

              {isExpanded && (

                <div className="m1-event-details">

                  <h4>Informations générales</h4>

                  <p>
                    <strong>Type :</strong> {event.type}
                  </p>
                  <p><strong>Portée :</strong> {event.scopeLabel || event.scope || "Non renseignée"}</p>
                  <p><strong>Format :</strong> {event.formatLabel || event.format || "Non renseigné"}</p>
                  <p><strong>Délai réglementaire :</strong> {event.minimumSubmissionDays != null ? `${event.minimumSubmissionDays} jours` : "Non configuré"}</p>
                  <p><strong>Circuit de validation :</strong> {event.validationRoute?.length ? event.validationRoute.join(" → ") : "Non renseigné"}</p>
                  {event.currentValidationLevel && <p><strong>Niveau actuel :</strong> {event.currentValidationLevel}</p>}

                  <p>

                    <UserRound size={15} />

                    {" "}

                    <strong>Organisateur :</strong>

                    {" "}{event.organizer || "Non renseigné"}

                  </p>

                  <p>

                    <strong>Institution :</strong>

                    {" "}{event.institution || "Non renseignée"}

                  </p>

                  <p>

                    <MapPin size={15} />

                    {" "}

                    <strong>Lieu :</strong>

                    {" "}{event.location || "Non renseigné"}

                  </p>

                  <p>

                    <strong>Date de début :</strong>

                    {" "}{formatDate(event.startDate)}

                  </p>

                  <p>

                    <strong>Date de fin :</strong>

                    {" "}{formatDate(event.endDate)}

                  </p>

                  {/* DESCRIPTION */}

                  <h4>Description</h4>

                  <p>

                    {event.description ||
                      "Aucune description renseignée."}

                  </p>

                  {/* DOSSIER DOCUMENTAIRE */}
                  <DocumentUpload eventId={event.id} readOnly={true} />

                  {/* OBJECTIFS */}

                  <h4>Objectifs scientifiques</h4>

                  <p>

                    {event.objectives ||
                      "Aucun objectif renseigné."}

                  </p>

                  {/* BUDGET */}

                  <h4>Informations financières</h4>

                  <p>

                    <strong>Budget demandé :</strong>

                    {" "}{formatBudget(event.budget)}

                  </p>

                  {event.budgetItems?.length > 0 ? (
                    <div className="m1-event-calendar">
                      <strong>Postes budgétaires</strong>
                      {event.budgetItems.map((item, index) => (
                        <p key={item.id ?? index}>{item.label} : {formatBudget(item.amount)}</p>
                      ))}
                    </div>
                  ) : <p>Aucun poste budgétaire renseigné.</p>}

                  {event.approvedBudget != null && (

                    <p>

                      <strong>Budget accordé :</strong>

                      {" "}{formatBudget(event.approvedBudget)}

                    </p>

                  )}

                  {event.budgetCode && (

                    <p>

                      <strong>Code budgétaire :</strong>

                      {" "}{event.budgetCode}

                    </p>

                  )}

                  {/* THEMATIQUES */}

                  <h4 className="m1-event-section-title">

                    <BookOpen size={19} />

                    Thématiques scientifiques

                  </h4>

                  {event.themes?.length > 0 ? (

                    <div className="m1-event-themes">

                      {event.themes.map(theme => (

                        <div
                          className="m1-event-theme"
                          key={theme.id}
                        >

                          <strong>{theme.name}</strong>

                          {theme.description && (

                            <p>{theme.description}</p>

                          )}

                        </div>

                      ))}

                    </div>

                  ) : (

                    <p>
                      Aucune thématique renseignée.
                    </p>

                  )}

                  {/* APPEL A COMMUNICATIONS */}

                  <h4 className="m1-event-section-title">

                    <FileText size={19} />

                    Appel à communications

                  </h4>

                  {event.hasCallForPapers ? (

                    <div className="m1-event-calendar">

                      <p>

                        <strong>Ouverture des soumissions :</strong>

                        {" "}{formatDate(event.submissionStart)}

                      </p>

                      <p>

                        <strong>Clôture des soumissions :</strong>

                        {" "}{formatDate(event.submissionDeadline)}

                      </p>

                      <p>

                        <strong>Fin des évaluations :</strong>

                        {" "}{formatDate(event.reviewDeadline)}

                      </p>

                      <p>

                        <strong>Notification aux auteurs :</strong>

                        {" "}{formatDate(event.notificationDate)}

                      </p>

                      <strong>Instructions aux auteurs</strong>

                      <p>

                        {event.submissionInstructions ||
                          "Aucune instruction renseignée."}

                      </p>

                    </div>

                  ) : (

                    <p>
                      Aucun appel à communications configuré.
                    </p>

                  )}

                  {/* MOTIF DU REFUS */}

                  {event.status.startsWith("Refusé") && (

                    <div className="m1-refusal-box">

                      <strong>Motif du refus</strong>

                      <p>

                        {event.reason ||
                          "Motif non renseigné."}

                      </p>

                    </div>

                  )}

                  {/* HISTORIQUE */}

                  <div className="m1-event-history">

                    <p>

                      <strong>Créé le :</strong>

                      {" "}{formatDate(event.createdAt)}

                    </p>

                    {event.submittedAt && (

                      <p>

                        <strong>Soumis le :</strong>

                        {" "}{formatDate(event.submittedAt)}

                      </p>

                    )}

                    {event.publishedAt && (

                      <p>

                        <strong>Publié le :</strong>

                        {" "}{formatDate(event.publishedAt)}

                      </p>

                    )}

                  </div>

                </div>

              )}

            </div>

          );

        })}

        {/* LISTE VIDE */}

        {filteredEvents.length === 0 && (

          <div className="m1-empty">

            <CalendarDays size={40} />

            <h3>Aucune manifestation trouvée</h3>

            <p>

              {events.length === 0
                ? "Créez votre première manifestation scientifique."
                : "Modifiez vos critères de recherche."}

            </p>

            {events.length > 0 && (

              <button
                type="button"
                className="m1-secondary-btn"
                onClick={() => {
                  setSearch("");
                  setFilter("Tous");
                }}
              >

                Réinitialiser les filtres

              </button>

            )}

          </div>

        )}

      </div>

    </section>

  );
}

export default EventList;