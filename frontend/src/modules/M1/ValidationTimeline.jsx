import { History } from "lucide-react";
import "./M1.css";

const formatDate = (value) =>
  value
    ? new Date(value).toLocaleString("fr-FR", { timeZone: "Africa/Algiers" })
    : "Date non enregistrée";

const NEXT_STEP = {
  "Brouillon": "Soumission",
  "Refusé N2": "Correction du dossier",
  "Refusé N3": "Correction du dossier",
  "En attente N2": "Décision faculté",
  "En attente N3": "Décision rectorat",
  "Validé": "Manifestation publiée",
};

function entries(event) {
  const list = [
    ...(event.validations || []).map((v) => ({
      ...v,
      time: v.created_at,
      title: `${v.level} — ${v.decision === "APPROVED" ? "Accepté" : "Refusé"}`,
      tone: v.decision === "APPROVED" ? "ok" : "ko",
    })),
    ...(event.submittedAt
      ? [{ id: "submission", time: event.submittedAt, title: "Dernière soumission" }]
      : []),
    ...(event.publishedAt
      ? [{ id: "publication", time: event.publishedAt, title: "Publication", tone: "ok" }]
      : []),
  ].sort((a, b) => new Date(a.time) - new Date(b.time));

  return [{ id: "creation", time: event.createdAt, title: "Création" }, ...list];
}

export default function ValidationTimeline({ events = [], selectedId, setSelectedId }) {
  const event = events.find((e) => e.id === selectedId);

  return (
    <section className="m1-events m1-history">
      <div className="m1-history-head">
        <h2><History size={22} aria-hidden="true" /> Historique des validations</h2>
        <select
          className="m1-history-select"
          aria-label="Manifestation"
          value={selectedId ?? ""}
          onChange={(e) => setSelectedId(Number(e.target.value))}
        >
          <option value="">Choisir une manifestation</option>
          {events.map((e) => <option key={e.id} value={e.id}>{e.title}</option>)}
        </select>
      </div>

      {event && (
        <>
          <div className="m1-history-summary">
            <h3>{event.title}</h3>
            <span className="m1-history-badge">{event.status}</span>
          </div>

          <ol className="m1-history-list">
            {entries(event).map((item) => (
              <li key={item.id} className={item.tone ? `is-${item.tone}` : ""}>
                <strong>{item.title}</strong>
                <time>{formatDate(item.time)}</time>
                {item.validator_name && <p>Responsable : {item.validator_name}</p>}
                {item.comment && <p>{item.comment}</p>}
                {item.allocated_resources && <p>Ressources : {item.allocated_resources}</p>}
                {item.allocated_budget != null && (
                  <p>Budget : {item.allocated_budget} DA — {item.budget_code}</p>
                )}
              </li>
            ))}
          </ol>

          <p className="m1-history-next">
            <span>Prochaine étape</span>
            <strong>{NEXT_STEP[event.status] || event.status}</strong>
          </p>
        </>
      )}
    </section>
  );
}
