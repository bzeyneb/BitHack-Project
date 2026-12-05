
import { useEffect, useState } from "react";

import {
  CalendarDays,
  MapPin,
  Building2,
  ArrowRight,
  Search,
  GraduationCap,
  Globe,
  Users,
  BookOpen,
  Clock,
  Sparkles,
  RefreshCw,
  X,
  ArrowUpRight,
  FileText,
  Layers,
  CalendarCheck,
} from "lucide-react";

import { publicEvents } from "./api";

import "./M2.css";


// ==========================================
// TYPES DE MANIFESTATIONS
// ==========================================

const eventTypes = [
  ["CONFERENCE", "Conférence"],
  ["NATIONAL_CONFERENCE", "Conférence nationale"],
  ["INTL_CONFERENCE", "Conférence internationale"],
  ["COLLOQUIUM", "Colloque"],
  ["SEMINAR", "Séminaire"],
  ["WORKSHOP", "Atelier"],
  ["CONGRESS", "Congrès"],
  ["STUDY_DAY", "Journée d'étude"],
  ["OTHER", "Autre"],
];

const submissionStatuses = {
  OPEN: "Soumissions ouvertes",
  UPCOMING: "Ouverture prochaine",
  CLOSED: "Soumissions clôturées",
  NOT_CONFIGURED: "Sans appel à communications",
};

const eventStatuses = {
  UPCOMING: "À venir",
  ONGOING: "En cours",
  FINISHED: "Terminé",
  TO_BE_ANNOUNCED: "À annoncer",
};


// ==========================================
// FORMATAGE
// ==========================================

function formatDate(value) {

  if (!value) return "À annoncer";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "À annoncer";
  }

  return date.toLocaleDateString("fr-FR", {
    timeZone: "Africa/Algiers",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

function getSubmissionStatus(event, now) {

  if (!event.submission_start || !event.submission_deadline) {
    return "NOT_CONFIGURED";
  }

  if (now < new Date(event.submission_start).getTime()) {
    return "UPCOMING";
  }

  if (now > new Date(event.submission_deadline).getTime()) {
    return "CLOSED";
  }

  return "OPEN";
}

function getEventStatus(event, now) {

  if (!event.start_date || !event.end_date) {
    return "TO_BE_ANNOUNCED";
  }

  if (now < new Date(event.start_date).getTime()) {
    return "UPCOMING";
  }

  if (now > new Date(event.end_date).getTime()) {
    return "FINISHED";
  }

  return "ONGOING";
}


// ==========================================
// COMPTE A REBOURS
// ==========================================

function Countdown({ target, now, label }) {

  if (!target) return null;

  const remaining = new Date(target).getTime() - now;

  if (!Number.isFinite(remaining) || remaining <= 0) {
    return null;
  }

  const days = Math.floor(remaining / 86400000);

  const hours = Math.floor(
    (remaining % 86400000) / 3600000
  );

  const minutes = Math.floor(
    (remaining % 3600000) / 60000
  );

  return (
    <div className="m2-countdown">

      <div className="m2-countdown-label">
        <Clock size={15} />
        {label}
      </div>

      <div className="m2-countdown-values">

        <div>
          <strong>{String(days).padStart(2, "0")}</strong>
          <small>Jours</small>
        </div>

        <span>:</span>

        <div>
          <strong>{String(hours).padStart(2, "0")}</strong>
          <small>Heures</small>
        </div>

        <span>:</span>

        <div>
          <strong>{String(minutes).padStart(2, "0")}</strong>
          <small>Min</small>
        </div>

      </div>

    </div>
  );
}


// ==========================================
// CARTE STATISTIQUE
// ==========================================

function StatCard({ icon: Icon, value, label, color }) {

  return (
    <div className={`m2-stat-card ${color}`}>

      <div className="m2-stat-icon">
        <Icon size={23} />
      </div>

      <div>
        <strong>{value}</strong>
        <span>{label}</span>
      </div>

    </div>
  );
}


// ==========================================
// CARTE MANIFESTATION
// ==========================================

function EventCard({ event, now }) {

  const submissionStatus = getSubmissionStatus(event, now);

  const eventStatus = getEventStatus(event, now);

  const themes = event.themes || [];

  const statistics = event.statistics || {};

  const description =
    event.description ||
    event.objectives ||
    "Découvrez cette manifestation scientifique.";

  const countdownTarget =
    submissionStatus === "OPEN"
      ? event.submission_deadline
      : submissionStatus === "UPCOMING"
        ? event.submission_start
        : eventStatus === "UPCOMING"
          ? event.start_date
          : null;

  const countdownLabel =
    submissionStatus === "OPEN"
      ? "Clôture des soumissions dans"
      : submissionStatus === "UPCOMING"
        ? "Ouverture des soumissions dans"
        : "Début de la manifestation dans";

  return (
    <article className="m2-event-card">

      <div className="m2-card-top">

        <div className="m2-event-icon">
          <GraduationCap size={28} />
        </div>

        <span
          className={`m2-event-status ${eventStatus.toLowerCase()}`}
        >
          {eventStatuses[eventStatus]}
        </span>

      </div>

      <span className="m2-tag">
        {event.event_type_label}
      </span>

      <h2>{event.title}</h2>

      <p className="m2-meta">
        <Building2 size={17} />
        {event.institution_name}
      </p>

      <p className="m2-meta">
        <CalendarDays size={17} />
        {formatDate(event.start_date)}
        {" — "}
        {formatDate(event.end_date)}
      </p>

      <p className="m2-meta">
        <MapPin size={17} />
        {event.location || "Lieu à annoncer"}
      </p>

      <p className="m2-card-description">
        {description.slice(0, 150)}
        {description.length > 150 ? "…" : ""}
      </p>

      {themes.length > 0 && (
        <div className="m2-card-themes">

          {themes.slice(0, 3).map(theme => (
            <span key={theme.id}>
              {theme.name}
            </span>
          ))}

          {themes.length > 3 && (
            <span>+{themes.length - 3}</span>
          )}

        </div>
      )}

      <div className="m2-card-metrics">

        <span>
          <BookOpen size={16} />
          {statistics.themes_count ?? themes.length} thèmes
        </span>

        <span>
          <Users size={16} />
          {statistics.committee_count ?? event.committee?.length ?? 0}
          {" membres"}
        </span>

        {event.duration_days != null && (
          <span>
            <CalendarCheck size={16} />
            {event.duration_days} j
          </span>
        )}

      </div>

      <div
        className={`m2-submission-status ${submissionStatus.toLowerCase()}`}
      >
        <FileText size={16} />
        {submissionStatuses[submissionStatus]}
      </div>

      <Countdown
        target={countdownTarget}
        now={now}
        label={countdownLabel}
      />

      <a
        className="m2-action"
        href={`/?publicEvent=${encodeURIComponent(event.slug)}`}
      >
        Découvrir la manifestation
        <ArrowRight size={18} />
      </a>

    </article>
  );
}


// ==========================================
// CATALOGUE PUBLIC
// ==========================================

export default function PublicEvents() {

  const [allEvents, setAllEvents] = useState([]);

  const [events, setEvents] = useState([]);

  const [error, setError] = useState("");

  const [loading, setLoading] = useState(true);

  const [search, setSearch] = useState("");

  const [type, setType] = useState("");

  const [submission, setSubmission] = useState("");

  const [retry, setRetry] = useState(0);

  const [now, setNow] = useState(Date.now());

  const hasFilters = Boolean(
    search.trim() || type || submission
  );


  // Actualisation du compte à rebours

  useEffect(() => {

    const timer = setInterval(() => {
      setNow(Date.now());
    }, 1000);

    return () => clearInterval(timer);

  }, []);


  // Statistiques générales du catalogue

  useEffect(() => {

    const controller = new AbortController();

    publicEvents({}, controller.signal)

      .then(data => {
        if (!controller.signal.aborted) {
          setAllEvents(data);
        }
      })

      .catch(error => {
        if (error.name !== "AbortError") {
          console.error(error);
        }
      });

    return () => controller.abort();

  }, [retry]);


  // Recherche et filtres Django

  useEffect(() => {

    const controller = new AbortController();

    setLoading(true);
    setError("");

    const timer = setTimeout(async () => {

      try {

        const data = await publicEvents(
          {
            search,
            event_type: type,
            submission_status: submission,
          },
          controller.signal
        );

        if (!controller.signal.aborted) {

          setEvents(data);

          if (!hasFilters) {
            setAllEvents(data);
          }
        }

      } catch (error) {

        if (!controller.signal.aborted) {
          setError(error.message);
        }

      } finally {

        if (!controller.signal.aborted) {
          setLoading(false);
        }
      }

    }, 300);

    return () => {

      clearTimeout(timer);
      controller.abort();

    };

  }, [search, type, submission, retry, hasFilters]);


  // Statistiques calculées à partir des données

  const openCalls = allEvents.filter(
    event => getSubmissionStatus(event, now) === "OPEN"
  ).length;

  const upcomingEvents = allEvents.filter(
    event => getEventStatus(event, now) === "UPCOMING"
  ).length;

  const internationalEvents = allEvents.filter(
    event => event.event_type === "INTL_CONFERENCE"
  ).length;


  function resetFilters() {

    setSearch("");
    setType("");
    setSubmission("");
  }


  return (

    <main className="m2-page m2-catalog">

      {/* NAVIGATION */}

      <header className="m2-public-header">

        <a className="m2-brand" href="/?publicEvents=1">

          <div className="m2-brand-icon">
            <GraduationCap size={27} />
          </div>

          <div>
            <strong>ScienceHub</strong>
            <small>Manifestations scientifiques</small>
          </div>

        </a>

        <a className="m2-login-link" href="/">
          Espace universitaire
          <ArrowUpRight size={17} />
        </a>

      </header>


      {/* HERO */}

      <section className="m2-hero m2-catalog-hero">

        <div className="m2-hero-decoration" />

        <div className="m2-hero-content">

          <span className="m2-hero-badge">
            <Sparkles size={16} />
            ESPACE SCIENTIFIQUE UNIVERSITAIRE
          </span>

          <h1>
            La science nous rassemble.
            <span> L'innovation nous inspire.</span>
          </h1>

          <p>
            Découvrez les manifestations scientifiques,
            partagez vos recherches et développez
            de nouvelles collaborations universitaires.
          </p>

          <a className="m2-hero-button" href="#manifestations">
            Explorer les manifestations
            <ArrowRight size={18} />
          </a>

        </div>

      </section>


      {/* STATISTIQUES */}

      <section className="m2-public-stats">

        <StatCard
          icon={Layers}
          value={allEvents.length}
          label="Manifestations publiées"
          color="blue"
        />

        <StatCard
          icon={CalendarDays}
          value={upcomingEvents}
          label="Événements à venir"
          color="purple"
        />

        <StatCard
          icon={FileText}
          value={openCalls}
          label="Appels ouverts"
          color="green"
        />

        <StatCard
          icon={Globe}
          value={internationalEvents}
          label="Conférences internationales"
          color="orange"
        />

      </section>


      {/* CATALOGUE */}

      <section
        id="manifestations"
        className="m2-catalog-section"
      >

        <div className="m2-section-heading">

          <div>

            <small>EXPLORER & DÉCOUVRIR</small>

            <h2>Manifestations scientifiques</h2>

            <p>
              Trouvez les événements qui correspondent
              à vos intérêts scientifiques.
            </p>

          </div>

          <button
            type="button"
            className="m2-refresh-button"
            onClick={() => setRetry(value => value + 1)}
            disabled={loading}
          >
            <RefreshCw size={17} />
            Actualiser
          </button>

        </div>


        {/* FILTRES */}

        <div className="m2-filters m2-smart-filters">

          <div className="m2-search-field">

            <Search size={20} />

            <input
              aria-label="Rechercher une manifestation"
              placeholder="Titre, thème, institution, lieu..."
              value={search}
              onChange={event => setSearch(event.target.value)}
            />

            {search && (
              <button
                type="button"
                aria-label="Effacer la recherche"
                onClick={() => setSearch("")}
              >
                <X size={17} />
              </button>
            )}

          </div>

          <select
            aria-label="Type de manifestation"
            value={type}
            onChange={event => setType(event.target.value)}
          >

            <option value="">Tous les types</option>

            {eventTypes.map(([value, label]) => (

              <option key={value} value={value}>
                {label}
              </option>

            ))}

          </select>

          <select
            aria-label="Statut des soumissions"
            value={submission}
            onChange={event => setSubmission(event.target.value)}
          >

            <option value="">Tous les appels</option>

            <option value="OPEN">
              Soumissions ouvertes
            </option>

            <option value="UPCOMING">
              Ouverture prochaine
            </option>

            <option value="CLOSED">
              Soumissions clôturées
            </option>

            <option value="NOT_CONFIGURED">
              Sans appel à communications
            </option>

          </select>

          {hasFilters && (
            <button
              type="button"
              className="m2-reset-button"
              onClick={resetFilters}
            >
              <X size={16} />
              Réinitialiser
            </button>
          )}

        </div>


        {/* CHARGEMENT */}

        {loading ? (

          <div className="m2-loading" role="status">

            <RefreshCw size={30} />

            <p>Chargement des manifestations...</p>

          </div>

        ) : error ? (

          <div className="m2-empty" role="alert">

            <h2>Impossible de charger les manifestations</h2>

            <p>{error}</p>

            <button onClick={() => setRetry(value => value + 1)}>
              Réessayer
            </button>

          </div>

        ) : (

          <>

            <p className="m2-summary" aria-live="polite">

              <strong>{events.length}</strong>

              {" manifestation(s) trouvée(s)"}

            </p>

            {events.length === 0 ? (

              <div className="m2-empty">

                <Search size={42} />

                <h2>
                  {hasFilters
                    ? "Aucun résultat"
                    : "Aucune manifestation publiée"}
                </h2>

                <p>
                  {hasFilters
                    ? "Essayez une autre recherche ou modifiez vos filtres."
                    : "Les manifestations validées apparaîtront ici."}
                </p>

                {hasFilters && (
                  <button onClick={resetFilters}>
                    Réinitialiser les filtres
                  </button>
                )}

              </div>

            ) : (

              <div className="m2-grid">

                {events.map(event => (

                  <EventCard
                    key={event.id}
                    event={event}
                    now={now}
                  />

                ))}

              </div>

            )}

          </>

        )}

      </section>


      {/* FOOTER */}

      <footer className="m2-public-footer">

        <div>
          <GraduationCap size={25} />
          <strong>ScienceHub</strong>
        </div>

        <p>
          Au service de la recherche et de
          l'innovation universitaire.
        </p>

        <span>
          © {new Date().getFullYear()} ScienceHub
        </span>

      </footer>

    </main>

  );
}
