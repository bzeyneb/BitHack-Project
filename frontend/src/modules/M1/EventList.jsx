
import { useState } from "react";

import {
  CalendarDays,
  Search,
  Wallet,
  FileText,
  MapPin,
  UserRound
} from "lucide-react";

import "./M1.css";

function EventList({
  events = [],
  onSelectEvent, onEditEvent
}) {

  const [search, setSearch] = useState("");

  const [filter, setFilter] = useState("Tous");

  const [selectedId, setSelectedId] = useState(null);

  // Recherche et filtrage
  const filteredEvents = events.filter(event => {

    const matchSearch = event.title
      .toLowerCase()
      .includes(search.toLowerCase());

    const matchStatus =
      filter === "Tous" ||
      event.status === filter;

    return matchSearch && matchStatus;
  });

  function getStatusClass(status) {

    if (status === "Validé")
      return "validated";

    if (status === "En attente N2")
      return "pending-n2";

    if (status === "En attente N3")
      return "pending-n3";

    if (status.startsWith("Refusé"))
      return "refused";

    return "draft";
  }

  function formatDate(date) {

    if (!date) return "Non renseignée";

    return new Date(
      date + "T00:00:00"
    ).toLocaleDateString("fr-FR");
  }

  function showDetails(eventId) {

    setSelectedId(
      selectedId === eventId ? null : eventId
    );

    onSelectEvent(eventId);
  }

  return (
    <section className="m1-events">

      <h2>Mes événements</h2>

      <p>Gérez et suivez vos manifestations.</p>

      {/* Recherche et filtres */}

      <div className="m1-event-filters">

        <div className="m1-search">

          <Search size={20} />

          <input
            type="text"
            placeholder="Rechercher un événement..."
            value={search}
            onChange={e => setSearch(e.target.value)}
          />

        </div>

        <select
          value={filter}
          onChange={e => setFilter(e.target.value)}
        >
          <option value="Tous">Tous les statuts</option>
          <option>En attente N2</option>
          <option>En attente N3</option>
          <option>Validé</option>
          <option>Brouillon</option>
          <option>Refusé N2</option>
          <option>Refusé N3</option>
        </select>

      </div>

      <p>{filteredEvents.length} événement(s)</p>

      {/* Liste des manifestations */}

      <div className="m1-event-list">

        {filteredEvents.map(event => (

          <div
            className="m1-event-card"
            key={event.id}
          >

            <div className="m1-event-top">

              <div className="m1-event-icon">
                <CalendarDays size={28} />
              </div>

              <div className="m1-event-info">
                <h3>{event.title}</h3>
                <p>{event.type}</p>
              </div>

              <span className={
                `m1-status ${getStatusClass(event.status)}`
              }>
                {event.status}
              </span>

            </div>

            <div className="m1-event-bottom">

              <div className="m1-event-date">

                <CalendarDays size={17} />

                {formatDate(event.startDate)}

              </div>

              <div className="m1-event-budget">

                <Wallet size={17} />

                {Number(event.budget || 0)
                  .toLocaleString("fr-FR")} DA

              </div>

              <button
                className="m1-details-btn"
                onClick={() => showDetails(event.id)}
              >
                {selectedId === event.id
                  ? "Fermer"
                  : "Voir détails"}
              </button>

            </div>

            {(["Brouillon","Refusé N2","Refusé N3"].includes(event.status)) && <button className="m1-details-btn" onClick={()=>onEditEvent?.(event)}>Modifier / soumettre</button>}
            {event.status === "Validé" && event.slug && <a href={`/?publicEvent=${encodeURIComponent(event.slug)}`} target="_blank" rel="noreferrer">Page publique</a>}
            {/* Informations détaillées */}

            {selectedId === event.id && (

              <div className="m1-event-details">

                <p>
                  <strong>Type :</strong> {event.type}
                </p>

                <p>
                  <UserRound size={15} />
                  {" "}
                  <strong>Organisateur :</strong>
                  {" "}{event.organizer}
                </p>

                <p>
                  <MapPin size={15} />
                  {" "}
                  <strong>Lieu :</strong>
                  {" "}{event.location}
                </p>

                <p>
                  <strong>Date de début :</strong>
                  {" "}{formatDate(event.startDate)}
                </p>

                <p>
                  <strong>Date de fin :</strong>
                  {" "}{formatDate(event.endDate)}
                </p>

                <p>
                  <strong>Objectifs scientifiques :</strong>
                </p>

                <p>
                  {event.objectives ||
                    "Objectifs détaillés dans les documents joints."}
                </p>

                <p>
                  <strong>Budget demandé :</strong>
                  {" "}
                  {Number(event.budget || 0)
                    .toLocaleString("fr-FR")} DA
                </p>

                {/* Documents joints */}

                <h4>Documents joints</h4>

                {event.documents?.length > 0 ? (

                  event.documents.map((file, index) => (

                    <div
                      className="m1-document-card"
                      key={index}
                    >

                      <div className="m1-document-icon">
                        <FileText size={23} />
                      </div>

                      <div className="m1-document-info">

                        <strong>
                          <a href={file.url}>{file.name}</a>
                        </strong>

                        <span>
                          {(file.size / 1024).toFixed(1)} Ko
                        </span>

                        <span>
                          Cliquez sur le nom pour télécharger
                        </span>

                      </div>

                    </div>

                  ))

                ) : (
                  <p>Aucun document joint.</p>
                )}

                {/* Motif du refus */}

                {event.status.startsWith("Refusé") && (

                  <div className="m1-refusal-box">

                    <strong>Motif du refus</strong>

                    <p>
                      {event.reason ||
                        "Motif non renseigné."}
                    </p>

                  </div>

                )}

              </div>

            )}

          </div>

        ))}

        {/* Liste vide */}

        {filteredEvents.length === 0 && (

          <div className="m1-empty">

            <CalendarDays size={40} />

            <h3>Aucune manifestation trouvée</h3>

            <p>
              Créez une manifestation ou modifiez
              vos critères de recherche.
            </p>

          </div>

        )}

      </div>

    </section>
  );
}

export default EventList;
