
import {
  CalendarDays,
  FileText,
  Hourglass,
  CircleCheck,
  CircleX,
  Wallet,
} from "lucide-react";

import "./M1.css";

function Statistics({ events = [] }) {

  // ==============================
  // CALCUL DES STATISTIQUES
  // ==============================

  const total = events.length;

  const drafts = events.filter(
    event => event.status === "Brouillon"
  ).length;

  const pendingN2 = events.filter(
    event => event.status === "En attente N2"
  ).length;

  const pendingN3 = events.filter(
    event => event.status === "En attente N3"
  ).length;

  const pending = pendingN2 + pendingN3;

  const validated = events.filter(
    event => event.status === "Validé"
  ).length;

  const refusedN2 = events.filter(
    event => event.status === "Refusé N2"
  ).length;

  const refusedN3 = events.filter(
    event => event.status === "Refusé N3"
  ).length;

  const refused = refusedN2 + refusedN3;

  const completed = events.filter(
    event => event.status === "Terminé"
  ).length;

  // ==============================
  // CALCUL DU BUDGET ACCORDE
  // ==============================

  const budget = events
    .filter(event =>
      ["Validé", "Terminé"].includes(event.status)
    )
    .reduce((sum, event) => {
      const amount = Number(
        event.approvedBudget ?? 0
      );

      return sum + (
        Number.isFinite(amount) && amount >= 0
          ? amount
          : 0
      );
    }, 0);

  const formattedBudget = budget.toLocaleString(
    "fr-FR",
    {
      minimumFractionDigits: 0,
      maximumFractionDigits: 2,
    }
  );

  // ==============================
  // CONFIGURATION DES CARTES
  // ==============================

  const statistics = [
    {
      id: "total",
      label: "Total manifestations",
      value: total,
      icon: CalendarDays,
      color: "blue",
      description: "Toutes vos manifestations",
    },
    {
      id: "drafts",
      label: "Brouillons",
      value: drafts,
      icon: FileText,
      color: "gray",
      description: "En préparation",
    },
    {
      id: "pending",
      label: "En attente de validation",
      value: pending,
      icon: Hourglass,
      color: "orange",
      description: `Faculté : ${pendingN2} · Rectorat : ${pendingN3}`,
    },
    {
      id: "validated",
      label: "Manifestations validées",
      value: validated,
      icon: CircleCheck,
      color: "green",
      description: `${completed} manifestation(s) terminée(s)`,
    },
    {
      id: "refused",
      label: "Manifestations refusées",
      value: refused,
      icon: CircleX,
      color: "red",
      description: `Faculté : ${refusedN2} · Rectorat : ${refusedN3}`,
    },
    {
      id: "budget",
      label: "Budget accordé",
      value: `${formattedBudget} DA`,
      icon: Wallet,
      color: "purple",
      description: "Budget approuvé par le rectorat",
    },
  ];

  // ==============================
  // INTERFACE GRAPHIQUE
  // ==============================

  return (
    <section
      className="m1-statistics"
      aria-label="Statistiques des manifestations"
    >

      {statistics.map(stat => {

        const Icon = stat.icon;

        return (
          <article
            key={stat.id}
            className="m1-stat-card"
          >

            <div
              className={`m1-stat-icon ${stat.color}`}
            >
              <Icon size={24} aria-hidden="true" />
            </div>

            <h2>{stat.value}</h2>

            <p className="m1-stat-label">
              {stat.label}
            </p>

            <span className="m1-stat-description">
              {stat.description}
            </span>

          </article>
        );
      })}

    </section>
  );
}

export default Statistics;
