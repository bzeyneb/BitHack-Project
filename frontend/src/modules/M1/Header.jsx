
import { Bell, Plus } from "lucide-react";

import "./M1.css";

function Header({ setPage, user }) {

  // Nom de l'utilisateur connecté

  const fullName =
    user?.full_name?.trim() ||
    user?.username?.trim() ||
    "Organisateur";

  return (
    <header className="m1-header">

      <div className="m1-header-top">

        <div>

          <h1>Bienvenue, {fullName} </h1>

          <p>
            Gérez et suivez vos manifestations scientifiques.
          </p>

        </div>

        <button
          type="button"
          className="m1-notification"
          aria-label="Notifications"
          onClick={() => setPage("notifications")}
        >
          <Bell size={23} />
        </button>

      </div>

      <div className="m1-header-bottom">

        <div>

          <h2>Vue d'ensemble</h2>

          <p>
            Votre activité scientifique en un coup d'œil.
          </p>

        </div>

        <button
          type="button"
          className="m1-create-btn"
          onClick={() => setPage("create")}
        >
          <Plus size={20} />
          Créer un événement
        </button>

      </div>

    </header>
  );
}

export default Header;
