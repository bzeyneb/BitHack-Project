
import {
  AlertCircle,
  FileText,
  Clock,
  CheckCircle,
  ArrowRight,
  ListTodo,
} from "lucide-react";

import "./M1.css";

function PriorityActions({
  events = [],
  onEditEvent,
  onViewEvents,
}) {

  // Manifestations refusées

  const refusedEvents = events.filter(
    event =>
      event.status === "Refusé N2" ||
      event.status === "Refusé N3"
  );

  // Brouillons à compléter

  const draftEvents = events.filter(
    event => event.status === "Brouillon"
  );

  // Manifestations en attente

  const pendingEvents = events.filter(
    event =>
      event.status === "En attente N2" ||
      event.status === "En attente N3"
  );

  // Actions classées par priorité

  const actions = [
    ...refusedEvents.map(event => ({
      id: event.id,
      title: event.title,
      label: "Dossier à corriger",
      description:
        event.reason ||
        "Consultez le motif du refus et corrigez votre dossier.",
      priority: "Haute",
      color: "red",
      icon: AlertCircle,
      button: "Corriger",
      onClick: () => onEditEvent(event),
    })),

    ...draftEvents.map(event => ({
      id: event.id,
      title: event.title,
      label: "Brouillon à compléter",
      description:
        "Complétez les informations avant la soumission.",
      priority: "Moyenne",
      color: "orange",
      icon: FileText,
      button: "Continuer",
      onClick: () => onEditEvent(event),
    })),

    ...pendingEvents.map(event => ({
      id: event.id,
      title: event.title,
      label: "Validation en cours",
      description:
        event.status === "En attente N2"
          ? "Votre dossier attend la décision de la faculté."
          : "Votre dossier attend la décision du rectorat.",
      priority: "Suivi",
      color: "blue",
      icon: Clock,
      button: "Suivre",
      onClick: () => onViewEvents(event.id),
    })),
  ];

  return (
    <section className="priority-section">

      <div className="priority-header">

        <div className="priority-heading">
          <ListTodo size={24} />

          <div>
            <h2>Actions prioritaires</h2>

            <p>
              Identifiez les dossiers qui nécessitent
              votre attention.
            </p>
          </div>
        </div>

        <span className="priority-count">
          {actions.length} action(s)
        </span>

      </div>

      {actions.length === 0 ? (

        <div className="priority-empty">

          <CheckCircle size={36} />

          <h3>Vous êtes à jour !</h3>

          <p>
            Aucun dossier ne nécessite actuellement
            votre attention.
          </p>

        </div>

      ) : (

        <div className="priority-list">

          {actions.slice(0, 5).map(action => {

            const Icon = action.icon;

            return (
              <article
                key={action.id}
                className="priority-item"
              >

                <div
                  className={`priority-icon ${action.color}`}
                >
                  <Icon size={22} />
                </div>

                <div className="priority-info">

                  <div className="priority-item-top">

                    <span
                      className={`priority-badge ${action.color}`}
                    >
                      {action.priority}
                    </span>

                    <span className="priority-label">
                      {action.label}
                    </span>

                  </div>

                  <h3>{action.title}</h3>

                  <p>{action.description}</p>

                </div>

                <button
                  type="button"
                  className={`priority-button ${action.color}`}
                  onClick={action.onClick}
                >
                  {action.button}
                  <ArrowRight size={16} />
                </button>

              </article>
            );
          })}

          {actions.length > 5 && (
            <button
              type="button"
              className="priority-view-all"
              onClick={() => onViewEvents()}
            >
              Voir toutes les manifestations
              <ArrowRight size={16} />
            </button>
          )}

        </div>

      )}

    </section>
  );
}

export default PriorityActions;
