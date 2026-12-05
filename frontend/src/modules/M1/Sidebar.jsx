import {
  LayoutDashboard,
  CalendarDays,
  CalendarRange,
  SquarePlus,
  Users,
  Bell,
  GraduationCap,
} from "lucide-react";

import "./M1.css";

function Sidebar({ page, setPage, user }) {

  // Nom réel de l'utilisateur connecté

  const fullName =
    user?.full_name?.trim() ||
    user?.username?.trim() ||
    "Organisateur";

  // Initiales automatiques

  const initials = fullName
    .split(/\s+/)
    .slice(0, 2)
    .map(name => name.charAt(0).toUpperCase())
    .join("");

  return (
    <aside className="m1-sidebar">

      <div className="m1-logo">
        <GraduationCap size={35} />
        <h2>BitHack 2.0</h2>
      </div>

      <p className="m1-subtitle">
        Manifestations scientifiques
      </p>

      {/* PROFIL DYNAMIQUE */}

      <div className="m1-profile">

        <div className="m1-avatar">
          {initials}
        </div>

        <div>
          <strong>{fullName}</strong>
          <p>Organisateur</p>
        </div>

      </div>

      {/* MENU */}

      <nav className="m1-menu">

        <button
          type="button"
          className={page === "home" ? "active" : ""}
          onClick={() => setPage("home")}
        >
          <LayoutDashboard size={20} />
          Tableau de bord
        </button>

        <button
          type="button"
          className={page === "events" ? "active" : ""}
          onClick={() => setPage("events")}
        >
          <CalendarDays size={20} />
          Mes événements
        </button>

        <button
          type="button"
          className={page === "create" ? "active" : ""}
          onClick={() => setPage("create")}
        >
          <SquarePlus size={20} />
          Créer un événement
        </button>

        {/* EV04 - AGENDA SCIENTIFIQUE */}

        <button
          type="button"
          className={page === "agenda" ? "active" : ""}
          onClick={() => setPage("agenda")}
        >
          <CalendarRange size={20} />
          Agenda scientifique
        </button>

        <button
          type="button"
          className={page === "committee" ? "active" : ""}
          onClick={() => setPage("committee")}
        >
          <Users size={20} />
          Comité scientifique
        </button>

        <button
          type="button"
          className={page === "notifications" ? "active" : ""}
          onClick={() => setPage("notifications")}
        >
          <Bell size={20} />
          Notifications
        </button>

      </nav>

    </aside>
  );
}

export default Sidebar;