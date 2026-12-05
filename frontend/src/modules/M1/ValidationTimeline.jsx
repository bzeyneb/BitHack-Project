import {
  CheckCircle2,
  Clock,
  XCircle,
  Circle,
  ArrowRight,
  CalendarDays,
  History,
  Wallet,
  Globe,
  Send,
  AlertTriangle,
} from "lucide-react";

import "./M1.css";

const LEVELS = {
  N1: "Département",
  N2: "Faculté",
  N3: "Rectorat",
  N4: "Laboratoire",
};

function formatDate(value) {
  if (!value || !Number.isFinite(Date.parse(value))) {
    return "Date non enregistrée";
  }

  return new Date(value).toLocaleString("fr-FR", {
    timeZone: "Africa/Algiers",
  });
}

function formatMoney(value) {
  if (value === null || value === undefined) {
    return "Non renseigné";
  }

  return Number(value).toLocaleString("fr-FR", {
    maximumFractionDigits: 2,
  }) + " DA";
}

export default function ValidationTimeline({
  events = [],
  selectedId,
  setSelectedId,
}) {

  const event = events.find(
    (item) => String(item.id) === String(selectedId)
  );

  const route = Array.isArray(event?.validationRoute)
    ? event.validationRoute
    : Array.isArray(event?.validation_route)
      ? event.validation_route
      : [];

  const validations = Array.isArray(event?.validations)
    ? event.validations
    : [];

  const submittedAt = event?.submittedAt
    || event?.submitted_at;

  const publishedAt = event?.publishedAt
    || event?.published_at;

  const rawStatus = event?.rawStatus || "";

  const currentLevel =
    event?.currentValidationLevel ||
    event?.current_validation_level ||
    (rawStatus.startsWith("PENDING_")
      ? rawStatus.replace("PENDING_", "")
      : null);

  const currentValidations = submittedAt
    ? validations.filter(
        (item) =>
          Date.parse(item.created_at) >=
          Date.parse(submittedAt)
      )
    : [];

  const previousValidations = validations.filter(
    (item) => !currentValidations.includes(item)
  );

  const isPublished = [
    "PUBLISHED",
    "COMPLETED",
  ].includes(rawStatus);

  function getDecision(level) {
    return currentValidations
      .filter((item) => item.level === level)
      .sort(
        (a, b) =>
          Date.parse(b.created_at) -
          Date.parse(a.created_at)
      )[0];
  }

  const hasRejection = currentValidations.some(
    (item) => item.decision === "REJECTED"
  );

  function getStepStatus(level) {

    const decision = getDecision(level);

    if (decision?.decision === "REJECTED") {
      return "rejected";
    }

    if (decision?.decision === "APPROVED") {
      return "approved";
    }

    if (
      currentLevel === level &&
      !hasRejection &&
      rawStatus.startsWith("PENDING_")
    ) {
      return "pending";
    }

    return "waiting";
  }

  function getNextStep() {

    if (isPublished) {
      return "Manifestation publiée";
    }

    if (rawStatus === "CANCELLED") {
      return "Manifestation annulée";
    }

    if (hasRejection && rawStatus === "DRAFT") {
      return "Correction et nouvelle soumission";
    }

    if (rawStatus === "DRAFT") {
      return route.length
        ? `Soumission au niveau ${route[0]}`
        : "Préparation du dossier";
    }

    if (currentLevel) {
      return `Décision ${LEVELS[currentLevel] || currentLevel}`;
    }

    return "Circuit à vérifier";
  }

  const statusConfig = {
    approved: {
      icon: CheckCircle2,
      color: "#16a34a",
      background: "#f0fdf4",
      label: "Approuvé",
    },
    rejected: {
      icon: XCircle,
      color: "#dc2626",
      background: "#fef2f2",
      label: "Refusé",
    },
    pending: {
      icon: Clock,
      color: "#d97706",
      background: "#fffbeb",
      label: "En cours",
    },
    waiting: {
      icon: Circle,
      color: "#64748b",
      background: "#f8fafc",
      label: "À venir",
    },
  };

  function renderDecision(item) {

    const approved = item.decision === "APPROVED";

    const color = approved
      ? "#16a34a"
      : "#dc2626";

    const Icon = approved
      ? CheckCircle2
      : XCircle;

    return (
      <article
        key={item.id}
        style={{
          borderLeft: `3px solid ${color}`,
          padding: "14px 18px",
          marginBlock: 12,
          background: "#f8fafc",
          borderRadius: 8,
          color: "#1e293b",
        }}
      >
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 8,
            color,
          }}
        >
          <Icon size={19} />

          <strong>
            {item.level} — {LEVELS[item.level]}
            {" · "}
            {approved ? "Approuvé" : "Refusé"}
          </strong>
        </div>

        <small>{formatDate(item.created_at)}</small>

        {item.validator_name && (
          <p>
            Responsable : {item.validator_name}
          </p>
        )}

        {item.comment && (
          <p>
            <strong>
              {approved ? "Avis : " : "Motif du refus : "}
            </strong>

            {item.comment}
          </p>
        )}

        {item.allocated_resources && (
          <p>
            Ressources : {item.allocated_resources}
          </p>
        )}

        {item.allocated_budget != null && (
          <p>
            <Wallet size={16} />
            {" "}
            Budget accordé :
            {" "}
            {formatMoney(item.allocated_budget)}
          </p>
        )}

        {item.budget_code && (
          <p>
            Code budgétaire : {item.budget_code}
          </p>
        )}
      </article>
    );
  }

  return (
    <section className="m1-events">

      <h2>Suivi des validations</h2>

      <p>
        Consultez le circuit et les décisions
        de chaque manifestation scientifique.
      </p>

      <select
        value={selectedId ?? ""}
        aria-label="Choisir une manifestation"
        onChange={(e) =>
          setSelectedId(
            e.target.value === ""
              ? null
              : Number(e.target.value)
          )
        }
      >
        <option value="">
          Choisir une manifestation
        </option>

        {events.map((item) => (
          <option key={item.id} value={item.id}>
            {item.title}
          </option>
        ))}
      </select>

      {!event && (
        <p style={{ marginTop: 24 }}>
          Sélectionnez une manifestation pour
          consulter son circuit de validation.
        </p>
      )}

      {event && (
        <div style={{ marginTop: 24 }}>

          <h3>{event.title}</h3>

          <p>
            Statut actuel : <strong>{event.status}</strong>
          </p>

          {event.scopeLabel && (
            <p>Portée : {event.scopeLabel}</p>
          )}

          <div
            style={{
              padding: 18,
              marginBlock: 20,
              border: "1px solid #e2e8f0",
              borderRadius: 12,
            }}
          >
            <h3>Circuit de validation</h3>

            {route.length === 0 ? (
              <p>
                <AlertTriangle size={18} />
                {" "}
                Circuit non renseigné.
              </p>
            ) : (
              <div
                style={{
                  display: "flex",
                  flexWrap: "wrap",
                  alignItems: "center",
                  gap: 12,
                  marginTop: 18,
                }}
              >
                {route.map((level) => {

                  const state = getStepStatus(level);

                  const config = statusConfig[state];

                  const Icon = config.icon;

                  return (
                    <div
                      key={level}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 12,
                      }}
                    >
                      <div
                        style={{
                          minWidth: 110,
                          padding: 14,
                          textAlign: "center",
                          borderRadius: 10,
                          background: config.background,
                          border: `1px solid ${config.color}`,
                          color: config.color,
                        }}
                      >
                        <Icon size={24} />

                        <div>
                          <strong>{level}</strong>
                        </div>

                        <div>{LEVELS[level]}</div>

                        <small>{config.label}</small>
                      </div>

                      <ArrowRight
                        size={20}
                        color="#94a3b8"
                      />
                    </div>
                  );
                })}

                <div
                  style={{
                    padding: 14,
                    borderRadius: 10,
                    textAlign: "center",
                    background: isPublished
                      ? "#f0fdf4"
                      : "#f8fafc",
                    color: isPublished
                      ? "#16a34a"
                      : "#64748b",
                  }}
                >
                  <Globe size={24} />

                  <div>
                    <strong>Publication</strong>
                  </div>

                  <small>
                    {isPublished ? "Publiée" : "À venir"}
                  </small>
                </div>
              </div>
            )}

            <p style={{ marginTop: 20 }}>
              <strong>Prochaine étape :</strong>
              {" "}
              {getNextStep()}
            </p>
          </div>

          <h3>
            <History size={20} />
            {" "}
            Historique de la soumission actuelle
          </h3>

          <p>
            <CalendarDays size={16} />
            {" "}
            Création :
            {" "}
            {formatDate(event.createdAt)}
          </p>

          {submittedAt && (
            <p>
              <Send size={16} />
              {" "}
              Dernière soumission :
              {" "}
              {formatDate(submittedAt)}
            </p>
          )}

          {currentValidations.length === 0 && (
            <p>
              Aucune décision pour la soumission actuelle.
            </p>
          )}

          {[...currentValidations]
            .sort(
              (a, b) =>
                Date.parse(a.created_at) -
                Date.parse(b.created_at)
            )
            .map(renderDecision)}

          {isPublished && publishedAt && (
            <div
              style={{
                background: "#f0fdf4",
                color: "#15803d",
                padding: 16,
                borderRadius: 10,
                marginBlock: 16,
              }}
            >
              <CheckCircle2 size={20} />
              {" "}
              <strong>
                Manifestation publiée
              </strong>

              <p>{formatDate(publishedAt)}</p>
            </div>
          )}

          {previousValidations.length > 0 && (
            <details style={{ marginTop: 24 }}>

              <summary style={{ cursor: "pointer" }}>
                Historique des anciennes décisions
                {" "}
                ({previousValidations.length})
              </summary>

              {[...previousValidations]
                .sort(
                  (a, b) =>
                    Date.parse(b.created_at) -
                    Date.parse(a.created_at)
                )
                .map(renderDecision)}

            </details>
          )}

        </div>
      )}

    </section>
  );
}