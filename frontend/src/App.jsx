import { useEffect, useState } from "react";

import {
  LogOut,
  UserCircle,
  LayoutDashboard,
  GraduationCap,
  Building2,
  Landmark,
  Globe,
  FlaskConical,
  Network,
} from "lucide-react";

// M2 — Pages publiques
import PublicEvents from "./modules/M2/PublicEvents";
import PublicEventDetails from "./modules/M2/PublicEventDetails";

// M1 — Espaces privés
import ActivateAccount from "./modules/M1/ActivateAccount";
import Dashboard from "./modules/M1/Dashboard";
import FirstLevelValidation from "./modules/M1/FirstLevelValidation";
import N2Validation from "./modules/M1/N2Validation";
import N3Validation from "./modules/M1/N3Validation";
import Login from "./modules/M1/Login";
import ResearcherSpace from "./modules/M1/ResearcherSpace";

import {
  getCurrentUser,
  logoutUser,
} from "./modules/M1/api";

import "./modules/M1/M1.css";

function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeSpace, setActiveSpace] = useState("");
  const [loggingOut, setLoggingOut] = useState(false);

  // ==========================================
  // PARAMÈTRES DE NAVIGATION
  // ==========================================

  const params = new URLSearchParams(
    window.location.search
  );

  const invitationToken = params.get("invitation");

  const publicEventSlug = params.get("publicEvent");

  const isPublicEvents = params.has("publicEvents");

  const isPublicPage =
    params.has("publicEvent") || isPublicEvents;

  // ==========================================
  // VÉRIFIER LA SESSION DJANGO
  // ==========================================

  useEffect(() => {

    if (invitationToken || isPublicPage) {
      setLoading(false);
      return;
    }

    let active = true;

    async function checkSession() {
      try {
        const data = await getCurrentUser();

        if (active) {
          setUser(data);
        }
      } catch (err) {
        if (active) {
          setUser(null);

          if (!err.message.includes("401")) {
            setError(err.message);
          }
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    }

    checkSession();

    return () => {
      active = false;
    };

  }, [invitationToken, isPublicPage]);

  // ==========================================
  // CONNEXION
  // ==========================================

  function handleLogin(data) {
    setError("");
    setActiveSpace("");
    setUser(data);
  }

  // ==========================================
  // DÉCONNEXION
  // ==========================================

  async function handleLogout() {

    if (loggingOut) return;

    setLoggingOut(true);

    try {
      await logoutUser();

      setUser(null);
      setActiveSpace("");
      setError("");

    } catch (err) {

      setError(err.message);

    } finally {

      setLoggingOut(false);

    }
  }

  // ==========================================
  // ACTIVATION DU COMPTE EXTERNE
  // ==========================================

  if (invitationToken) {
    return (
      <ActivateAccount token={invitationToken} />
    );
  }

  // ==========================================
  // DÉTAIL PUBLIC D'UNE MANIFESTATION
  // ==========================================

  if (params.has("publicEvent")) {

    if (!publicEventSlug) {
      return <PublicEvents />;
    }

    return (
      <PublicEventDetails slug={publicEventSlug} />
    );
  }

  // ==========================================
  // CATALOGUE PUBLIC
  // ==========================================

  if (isPublicEvents) {
    return <PublicEvents />;
  }

  // ==========================================
  // CHARGEMENT
  // ==========================================

  if (loading) {
    return (
      <div className="m1-session-loading">

        <div className="m1-loading-spinner" />

        <h3>ScienceHub</h3>

        <p>Chargement de votre espace...</p>

      </div>
    );
  }

  // ==========================================
  // UTILISATEUR NON CONNECTÉ
  // ==========================================

  if (!user) {
    return (
      <>
        {error && (
          <p role="alert">{error}</p>
        )}

        <div
          style={{
            display: "flex",
            justifyContent: "flex-end",
            padding: "12px 24px",
          }}
        >
          <a
            href="/?publicEvents=1"
            className="m1-space-button"
          >
            <Globe size={18} />

            Manifestations publiques

          </a>
        </div>

        <Login onLogin={handleLogin} />
      </>
    );
  }

  // ==========================================
  // ESPACES AUTORISÉS — RBAC
  // ==========================================

  const roles = Array.isArray(user.roles)
    ? user.roles
    : [];

  const spaces = [];

  const institutionType = user.institution_type;
  const isInternal = user.is_external === false && Boolean(user.institution_id);
  const hasInternalInstitution = isInternal && [
    "UNIVERSITY", "FACULTY", "DEPARTMENT", "LABORATORY"
  ].includes(institutionType);

  // ==========================================
  // N3 — RECTORAT
  // ==========================================

  if (
    isInternal &&
    roles.includes("N3") &&
    institutionType === "UNIVERSITY"
  ) {
    spaces.push({
      id: "N3",
      label: "Rectorat — N3",
      icon: Landmark,
      component: <N3Validation />,
    });
  }

  // ==========================================
  // N2 — FACULTÉ
  // ==========================================

  if (
    isInternal &&
    roles.includes("N2") &&
    institutionType === "FACULTY"
  ) {
    spaces.push({
      id: "N2",
      label: "Faculté — N2",
      icon: Building2,
      component: <N2Validation />,
    });
  }

  // ==========================================
  // N1 — DÉPARTEMENT
  // ==========================================

  if (
    isInternal &&
    roles.includes("N1") &&
    institutionType === "DEPARTMENT"
  ) {
    spaces.push({
      id: "N1",
      label: "Département — N1",
      icon: Network,
      component: (
        <FirstLevelValidation
          key="N1"
          level="N1"
        />
      ),
    });
  }

  // ==========================================
  // N4 — LABORATOIRE
  // ==========================================

  if (
    isInternal &&
    roles.includes("N4") &&
    institutionType === "LABORATORY"
  ) {
    spaces.push({
      id: "N4",
      label: "Laboratoire — N4",
      icon: FlaskConical,
      component: (
        <FirstLevelValidation
          key="N4"
          level="N4"
        />
      ),
    });
  }

  // ==========================================
  // ESPACE ORGANISATEUR
  // ==========================================

  const organizerRoles = [
    "A2",
    "N1",
    "N2",
    "N3",
    "N4",
  ];

  const canOrganize = hasInternalInstitution && organizerRoles.some(
    (role) => roles.includes(role)
  );

  if (canOrganize) {
    spaces.push({
      id: "ORGANIZER",
      label: "Organisateur",
      icon: LayoutDashboard,
      component: <Dashboard user={user} />,
    });
  }

  // ==========================================
  // ESPACE CHERCHEUR
  // ==========================================

  if (user.has_committee_access) {
    spaces.push({
      id: "RESEARCHER",
      label: "Espace chercheur",
      icon: GraduationCap,
      component: <ResearcherSpace user={user} />,
    });
  }

  // ==========================================
  // ESPACE ACTUEL
  // ==========================================

  const currentSpace =
    spaces.find(
      (space) => space.id === activeSpace
    ) || spaces[0];

  // ==========================================
  // INTERFACE PRINCIPALE
  // ==========================================

  return (
    <>
      <div className="m1-session-bar">

        <div className="m1-session-user">

          <UserCircle size={32} />

          <div>

            <strong>{user.full_name}</strong>

            <small>
              {currentSpace?.label ||
                "Accès non autorisé"}
            </small>

            {user.institution && (
              <small>{user.institution}</small>
            )}

          </div>

        </div>

        {/* Navigation entre les espaces */}

        <nav
          className="m1-space-switcher"
          aria-label="Espaces disponibles"
        >

          {spaces.length > 1 &&
            spaces.map((space) => {

              const Icon = space.icon;

              return (
                <button
                  type="button"
                  key={space.id}
                  className={
                    currentSpace?.id === space.id
                      ? "m1-space-button active"
                      : "m1-space-button"
                  }
                  aria-pressed={
                    currentSpace?.id === space.id
                  }
                  onClick={() =>
                    setActiveSpace(space.id)
                  }
                >

                  <Icon size={18} />

                  {space.label}

                </button>
              );
            })}

          {/* Accès au catalogue public */}

          <a
            href="/?publicEvents=1"
            className="m1-space-button"
          >

            <Globe size={18} />

            Manifestations publiques

          </a>

        </nav>

        {/* Déconnexion */}

        <button
          type="button"
          className="m1-logout"
          onClick={handleLogout}
          disabled={loggingOut}
        >

          <LogOut size={18} />

          {loggingOut
            ? "Déconnexion..."
            : "Déconnexion"}

        </button>

      </div>

      {error && (
        <div
          className="researcher-error"
          role="alert"
        >
          {error}
        </div>
      )}

      {currentSpace ? (

        currentSpace.component

      ) : (

        <div className="m1-access-denied">

          <UserCircle size={50} />

          <h2>Accès non autorisé</h2>

          <p>
            Votre compte ne dispose pas des
            permissions nécessaires pour accéder
            à cet espace.
          </p>

        </div>

      )}

    </>
  );
}

export default App;