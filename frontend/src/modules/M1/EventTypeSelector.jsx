
import { useEffect, useState } from "react";

import {
  Flag,
  Globe,
  BookOpen,
  Lightbulb,
  Presentation,
  Users,
  GraduationCap,
  CalendarDays,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Clock,
  RefreshCw
} from "lucide-react";

import { getEV01Config } from "./api";

// ==========================================
// PRESENTATION VISUELLE DES TYPES OFFICIELS
// ==========================================

const typePresentation = {

  NATIONAL_CONFERENCE: {
    icon: Flag,
    description:
      "Rencontre scientifique à l'échelle nationale."
  },

  INTL_CONFERENCE: {
    icon: Globe,
    description:
      "Échanges scientifiques entre plusieurs pays."
  },

  NATIONAL_COLLOQUIUM: {
    icon: Users,
    description:
      "Rencontres et débats entre spécialistes nationaux."
  },

  INTL_COLLOQUIUM: {
    icon: Globe,
    description:
      "Rencontres scientifiques entre experts internationaux."
  },

  THEMATIC_SCHOOL: {
    icon: GraduationCap,
    description:
      "Formation scientifique intensive nationale ou internationale."
  },

  STUDY_DAY: {
    icon: BookOpen,
    description:
      "Approfondissement d'une thématique scientifique."
  },

  SEMINAR: {
    icon: Presentation,
    description:
      "Présentation et discussion de travaux scientifiques."
  },

  WORKSHOP: {
    icon: Lightbulb,
    description:
      "Apprentissage pratique et travail collaboratif."
  },

  DOCTORAL_DAY: {
    icon: GraduationCap,
    description:
      "Présentation et valorisation des travaux doctoraux."
  },

  ROUND_TABLE: {
    icon: Users,
    description:
      "Échanges et débats autour d'une question scientifique."
  }
};

// ==========================================
// ORDRE D'AFFICHAGE
// ==========================================

const typeOrder = [
  "NATIONAL_CONFERENCE",
  "INTL_CONFERENCE",
  "NATIONAL_COLLOQUIUM",
  "INTL_COLLOQUIUM",
  "THEMATIC_SCHOOL",
  "STUDY_DAY",
  "SEMINAR",
  "WORKSHOP",
  "DOCTORAL_DAY",
  "ROUND_TABLE"
];

// ==========================================
// COMPOSANT PRINCIPAL
// ==========================================

function EventTypeSelector({
  value,
  onChange,
  scope = "",
  onScopeChange,
  disabled = false
}) {

  const [config, setConfig] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  // ========================================
  // CHARGEMENT DU REFERENTIEL DJANGO
  // ========================================

  useEffect(() => {

    let active = true;

    async function loadConfig() {

      setLoading(true);
      setError("");

      try {

        const data = await getEV01Config();

        if (
          !Array.isArray(data?.event_types) ||
          !Array.isArray(data?.scopes) ||
          !Array.isArray(data?.submission_delays)
        ) {
          throw new Error(
            "Le référentiel reçu est invalide."
          );
        }

        if (active) {
          setConfig(data);
        }

      } catch (err) {

        if (active) {
          setConfig(null);

          setError(
            err.message ||
            "Impossible de charger le référentiel."
          );
        }

      } finally {

        if (active) {
          setLoading(false);
        }
      }
    }

    loadConfig();

    return () => {
      active = false;
    };

  }, [retry]);

  // ========================================
  // DONNEES DU REFERENTIEL
  // ========================================

  const eventTypes = (
    config?.event_types || []
  )
    .filter(type => type.is_active)
    .sort((a, b) => {

      const indexA = typeOrder.indexOf(
        a.event_type
      );

      const indexB = typeOrder.indexOf(
        b.event_type
      );

      return (
        (indexA === -1 ? 999 : indexA) -
        (indexB === -1 ? 999 : indexB)
      );
    });

  const scopes = config?.scopes || [];

  const delays =
    config?.submission_delays || [];

  function getScopeLabel(scopeValue) {

    return scopes.find(
      item => item.value === scopeValue
    )?.label || scopeValue;
  }

  function getMinimumDays(scopeValue) {

    return delays.find(
      item => item.scope === scopeValue
    )?.minimum_days ?? null;
  }

  // ========================================
  // TYPE ET PORTEE SELECTIONNES
  // ========================================

  const selectedType = eventTypes.find(
    type =>
      type.event_type === value ||
      type.label === value ||
      (
        value === "Workshop" &&
        type.event_type === "WORKSHOP"
      )
  );

  const allowedScopes = Array.isArray(
    selectedType?.allowed_scopes
  )
    ? selectedType.allowed_scopes
    : [];

  const selectedScope =
    allowedScopes.length === 1
      ? allowedScopes[0]
      : allowedScopes.includes(scope)
        ? scope
        : "";

  const minimumDays = selectedScope
    ? getMinimumDays(selectedScope)
    : null;

  // ========================================
  // SELECTION DU TYPE
  // ========================================

  function handleTypeChange(type) {

    const availableScopes = Array.isArray(
      type.allowed_scopes
    )
      ? type.allowed_scopes
      : [];

    const nextScope =
      availableScopes.length === 1
        ? availableScopes[0]
        : availableScopes.includes(scope)
          ? scope
          : "";

    onChange(type.event_type);

    if (typeof onScopeChange === "function") {
      onScopeChange(nextScope);
    }
  }

  // ========================================
  // INTERFACE
  // ========================================

  return (

    <div className="m1-type-selector">

      <div className="m1-type-heading">

        <h3>Choisissez votre manifestation</h3>

        <p>
          Sélectionnez le type officiel correspondant
          à votre projet scientifique.
        </p>

      </div>

      {/* CHARGEMENT */}

      {loading && (

        <div
          className="m1-type-selection"
          role="status"
        >

          <Loader2 size={22} />

          <span>
            Chargement du référentiel universitaire...
          </span>

        </div>

      )}

      {/* ERREUR API */}

      {!loading && error && (

        <div
          className="m1-type-selection"
          role="alert"
        >

          <AlertCircle size={22} />

          <span>{error}</span>

          <button
            type="button"
            disabled={disabled}
            onClick={() => setRetry(n => n + 1)}
          >

            <RefreshCw size={16} />

            Réessayer

          </button>

        </div>

      )}

      {/* REFERENTIEL VIDE */}

      {!loading &&
        !error &&
        eventTypes.length === 0 && (

          <div
            className="m1-type-selection"
            role="alert"
          >

            <AlertCircle size={22} />

            <span>
              Aucun type de manifestation actif.
              Contactez l'administration.
            </span>

          </div>

      )}

      {/* CARTES DES TYPES OFFICIELS */}

      {!loading &&
        !error &&
        eventTypes.length > 0 && (

          <div
            className="m1-type-grid"
            role="group"
            aria-label="Type de manifestation"
          >

            {eventTypes.map(type => {

              const presentation =
                typePresentation[type.event_type];

              const Icon =
                presentation?.icon || CalendarDays;

              const selected =
                selectedType?.event_type ===
                type.event_type;

              const availableScopes =
                Array.isArray(type.allowed_scopes)
                  ? type.allowed_scopes
                  : [];

              return (

                <button
                  key={type.event_type}
                  type="button"
                  disabled={
                    disabled ||
                    availableScopes.length === 0
                  }
                  aria-pressed={selected}
                  className={`m1-type-card ${
                    selected ? "selected" : ""
                  }`}
                  onClick={() =>
                    handleTypeChange(type)
                  }
                >

                  <div className="m1-type-card-top">

                    <div className="m1-type-icon">

                      <Icon size={25} />

                    </div>

                    {selected && (

                      <CheckCircle2
                        size={21}
                        className="m1-type-check"
                      />

                    )}

                  </div>

                  <strong>{type.label}</strong>

                  <span>
                    {presentation?.description ||
                      "Manifestation scientifique."}
                  </span>

                  <small className="m1-type-scope">

                    {availableScopes
                      .map(getScopeLabel)
                      .join(" / ") ||
                      "Portée non configurée"}

                  </small>

                </button>

              );
            })}

          </div>

      )}

      {/* ANCIEN TYPE NON AUTORISE */}

      {!loading &&
        !error &&
        value &&
        !selectedType && (

          <div
            className="m1-type-selection"
            role="alert"
          >

            <AlertCircle size={20} />

            <span>
              L'ancien type de cette manifestation
              n'est plus disponible. Veuillez
              sélectionner un type officiel.
            </span>

          </div>

      )}

      {/* TYPE SELECTIONNE */}

      {selectedType && !loading && !error && (

        <>

          <div
            className="m1-type-selection"
            role="status"
          >

            <CheckCircle2 size={20} />

            <span>
              Type sélectionné :
              {" "}
              <strong>
                {selectedType.label}
              </strong>
            </span>

          </div>

          {/* PORTEE AUTOMATIQUE */}

          {allowedScopes.length === 1 && (

            <div className="m1-type-selection">

              <Flag size={20} />

              <span>

                Portée :
                {" "}

                <strong>
                  {getScopeLabel(selectedScope)}
                </strong>

                {" — déterminée automatiquement"}

              </span>

            </div>

          )}

          {/* CHOIX DE LA PORTEE */}

          {allowedScopes.length > 1 && (

            <div className="m1-scope-selector">

              <div className="m1-type-heading">

                <h3>Portée de la manifestation</h3>

                <p>
                  Choisissez la portée correspondant
                  à votre projet scientifique.
                </p>

              </div>

              <div
                className="m1-type-grid"
                role="group"
                aria-label="Portée de la manifestation"
              >

                {allowedScopes.map(scopeValue => {

                  const Icon =
                    scopeValue === "INTERNATIONAL"
                      ? Globe
                      : Flag;

                  const days =
                    getMinimumDays(scopeValue);

                  const selected =
                    selectedScope === scopeValue;

                  return (

                    <button
                      key={scopeValue}
                      type="button"
                      disabled={
                        disabled ||
                        typeof onScopeChange !==
                          "function"
                      }
                      aria-pressed={selected}
                      className={`m1-type-card ${
                        selected ? "selected" : ""
                      }`}
                      onClick={() =>
                        onScopeChange(scopeValue)
                      }
                    >

                      <div className="m1-type-card-top">

                        <div className="m1-type-icon">

                          <Icon size={25} />

                        </div>

                        {selected && (

                          <CheckCircle2
                            size={21}
                            className="m1-type-check"
                          />

                        )}

                      </div>

                      <strong>
                        {getScopeLabel(scopeValue)}
                      </strong>

                      <span>

                        {days !== null
                          ? `Délai minimum : ${days} jours`
                          : "Délai non configuré"}

                      </span>

                    </button>

                  );
                })}

              </div>

              {!selectedScope && (

                <div
                  className="m1-type-selection"
                  role="status"
                >

                  <AlertCircle size={20} />

                  <span>
                    Veuillez sélectionner une portée.
                  </span>

                </div>

              )}

            </div>

          )}

          {/* DELAI REGLEMENTAIRE */}

          {selectedScope && (

            <div className="m1-type-selection">

              <Clock size={22} />

              <span>

                {minimumDays !== null ? (

                  <>

                    Délai réglementaire :
                    {" "}

                    <strong>
                      {minimumDays} jours minimum
                    </strong>

                    {" avant le début de la manifestation."}

                  </>

                ) : (

                  "Aucun délai réglementaire configuré pour cette portée."

                )}

              </span>

            </div>

          )}

        </>

      )}

    </div>

  );
}

export default EventTypeSelector;
