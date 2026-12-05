
import { useEffect, useState } from "react";

import {
  ArrowLeft,
  ArrowUpRight,
  GraduationCap,
  CalendarDays,
  MapPin,
  Building2,
  Users,
  BookOpen,
  Globe,
  Award,
  Clock,
  FileText,
  Target,
  CheckCircle2,
  CalendarCheck,
  RefreshCw,
  Info,
  UserRound,
  Sparkles,
  ChevronRight,
} from "lucide-react";

import { publicEvent } from "./api";

import "./M2.css";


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
    month: "long",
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

const submissionLabels = {
  OPEN: "Soumissions ouvertes",
  UPCOMING: "Ouverture prochaine",
  CLOSED: "Soumissions clôturées",
  NOT_CONFIGURED: "Sans appel à communications",
};

const eventLabels = {
  UPCOMING: "À venir",
  ONGOING: "En cours",
  FINISHED: "Terminé",
  TO_BE_ANNOUNCED: "À annoncer",
};

function getInitials(name) {

  return (name || "Membre")
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map(part => part.charAt(0).toUpperCase())
    .join("");
}


// ==========================================
// COMPTE A REBOURS
// ==========================================

function DetailCountdown({ target, now, label }) {

  if (!target) return null;

  const remaining = new Date(target).getTime() - now;

  if (!Number.isFinite(remaining) || remaining <= 0) {
    return null;
  }

  const values = [
    {
      value: Math.floor(remaining / 86400000),
      label: "Jours",
    },
    {
      value: Math.floor((remaining % 86400000) / 3600000),
      label: "Heures",
    },
    {
      value: Math.floor((remaining % 3600000) / 60000),
      label: "Minutes",
    },
    {
      value: Math.floor((remaining % 60000) / 1000),
      label: "Secondes",
    },
  ];

  return (

    <div className="m2-detail-countdown">

      <div className="m2-detail-countdown-label">
        <Clock size={17} />
        {label}
      </div>

      <div className="m2-detail-countdown-grid">

        {values.map(item => (

          <div key={item.label}>

            <strong>
              {String(item.value).padStart(2, "0")}
            </strong>

            <small>{item.label}</small>

          </div>

        ))}

      </div>

    </div>
  );
}


// ==========================================
// INDICATEUR SCIENTIFIQUE
// ==========================================

function DetailStat({ icon: Icon, value, label, color }) {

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
// TITRE DE SECTION
// ==========================================

function SectionTitle({ icon: Icon, title, subtitle }) {

  return (

    <div className="m2-detail-section-heading">

      <div className="m2-detail-section-icon">
        <Icon size={23} />
      </div>

      <div>

        <h2>{title}</h2>

        {subtitle && <p>{subtitle}</p>}

      </div>

    </div>
  );
}


// ==========================================
// CALENDRIER SCIENTIFIQUE
// ==========================================

function ScientificTimeline({ event, now }) {

  const milestones = [
    {
      title: "Ouverture des soumissions",
      date: event.submission_start,
      icon: FileText,
    },
    {
      title: "Clôture des soumissions",
      date: event.submission_deadline,
      icon: Clock,
    },
    {
      title: "Fin des évaluations",
      date: event.review_deadline,
      icon: Users,
    },
    {
      title: "Notification aux auteurs",
      date: event.notification_date,
      icon: CheckCircle2,
    },
    {
      title: "Début de la manifestation",
      date: event.start_date,
      icon: CalendarDays,
    },
    {
      title: "Fin de la manifestation",
      date: event.end_date,
      icon: CalendarCheck,
    },
  ];

  const nextIndex = milestones.findIndex(
    item => item.date &&
      new Date(item.date).getTime() > now
  );

  return (

    <div className="m2-scientific-timeline">

      {milestones.map((item, index) => {

        const Icon = item.icon;

        const completed = Boolean(
          item.date &&
          new Date(item.date).getTime() <= now
        );

        const next = index === nextIndex;

        const status = !item.date
          ? "unknown"
          : completed
            ? "completed"
            : next
              ? "next"
              : "pending";

        return (

          <div
            key={item.title}
            className={`m2-timeline-item ${status}`}
          >

            <div className="m2-timeline-marker">

              {completed
                ? <CheckCircle2 size={19} />
                : <Icon size={19} />}

            </div>

            <div className="m2-timeline-content">

              <strong>{item.title}</strong>

              <p>{formatDate(item.date)}</p>

              {next && (
                <span className="m2-timeline-next">
                  Prochaine échéance
                </span>
              )}

              {completed && (
                <small>Échéance passée</small>
              )}

            </div>

          </div>
        );
      })}

    </div>
  );
}


// ==========================================
// MEMBRE DU COMITE
// ==========================================

function CommitteeCard({ member }) {

  const isPresident = member.role === "PRESIDENT";

  return (

    <div
      className={`m2-committee-card ${
        isPresident ? "president" : ""
      }`}
    >

      <div className="m2-committee-avatar">

        {getInitials(member.name)}

      </div>

      <div className="m2-committee-information">

        <span className="m2-committee-role">

          {isPresident
            ? <Award size={14} />
            : <UserRound size={14} />}

          {member.role_label}

        </span>

        <h3>{member.name}</h3>

        <p>
          <Building2 size={15} />
          {member.affiliation}
        </p>

        {member.expertise && (

          <div className="m2-member-expertise">

            <small>Domaine d'expertise</small>

            <span>{member.expertise}</span>

          </div>

        )}

        <span className="m2-member-confirmed">

          <CheckCircle2 size={14} />

          Membre confirmé

        </span>

      </div>

    </div>
  );
}


// ==========================================
// PAGE PRINCIPALE
// ==========================================

export default function PublicEventDetails({ slug }) {

  const [event, setEvent] = useState(null);

  const [error, setError] = useState("");

  const [loading, setLoading] = useState(true);

  const [retry, setRetry] = useState(0);

  const [now, setNow] = useState(Date.now());


  // Chargement depuis Django

  useEffect(() => {

    const controller = new AbortController();

    setEvent(null);
    setError("");
    setLoading(true);

    async function loadEvent() {

      try {

        const data = await publicEvent(
          slug,
          controller.signal
        );

        if (!controller.signal.aborted) {
          setEvent(data);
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
    }

    loadEvent();

    return () => controller.abort();

  }, [slug, retry]);


  // Actualisation du compte à rebours

  useEffect(() => {

    const timer = setInterval(() => {
      setNow(Date.now());
    }, 1000);

    return () => clearInterval(timer);

  }, []);


  // Données scientifiques

  const themes = event?.themes || [];

  const committee = event?.committee || [];

  const statistics = event?.statistics || {};

  const president = committee.find(
    member => member.role === "PRESIDENT"
  );

  const reviewers = committee.filter(
    member => member.role === "REVIEWER"
  );

  const submissionStatus = event
    ? getSubmissionStatus(event, now)
    : "NOT_CONFIGURED";

  const eventStatus = event
    ? getEventStatus(event, now)
    : "TO_BE_ANNOUNCED";

  const countdownTarget =
    submissionStatus === "OPEN"
      ? event?.submission_deadline
      : submissionStatus === "UPCOMING"
        ? event?.submission_start
        : eventStatus === "UPCOMING"
          ? event?.start_date
          : null;

  const countdownLabel =
    submissionStatus === "OPEN"
      ? "Clôture des soumissions dans"
      : submissionStatus === "UPCOMING"
        ? "Ouverture des soumissions dans"
        : "Début de la manifestation dans";


  return (

    <main className="m2-page m2-event-detail">

      {/* NAVIGATION */}

      <header className="m2-public-header">

        <a
          className="m2-back-link"
          href="/?publicEvents=1"
        >
          <ArrowLeft size={19} />
          Toutes les manifestations
        </a>

        <a className="m2-login-link" href="/">
          Espace universitaire
          <ArrowUpRight size={17} />
        </a>

      </header>


      {/* CHARGEMENT */}

      {loading ? (

        <div className="m2-loading" role="status">

          <RefreshCw size={32} />

          <p>Chargement de la manifestation...</p>

        </div>

      ) : error ? (

        <div className="m2-empty" role="alert">

          <Info size={42} />

          <h2>Manifestation inaccessible</h2>

          <p>{error}</p>

          <button onClick={() => setRetry(value => value + 1)}>
            Réessayer
          </button>

        </div>

      ) : event && (

        <>

          {/* FIL D'ARIANE */}

          <div className="m2-breadcrumb">

            <a href="/?publicEvents=1">ScienceHub</a>

            <ChevronRight size={15} />

            <span>Manifestations</span>

            <ChevronRight size={15} />

            <span>{event.event_type_label}</span>

          </div>


          {/* HERO SCIENTIFIQUE */}

          <section className="m2-hero m2-detail-hero">

            <div className="m2-hero-decoration" />

            <div className="m2-detail-hero-content">

              <div className="m2-detail-hero-badges">

                <span className="m2-hero-badge">
                  <GraduationCap size={17} />
                  {event.event_type_label}
                </span>

                <span
                  className={`m2-event-status ${
                    eventStatus.toLowerCase()
                  }`}
                >
                  {eventLabels[eventStatus]}
                </span>

              </div>

              <h1>{event.title}</h1>

              <div className="m2-detail-hero-meta">

                <span>
                  <Building2 size={19} />
                  {event.institution_name}
                </span>

                <span>
                  <MapPin size={19} />
                  {event.location || "Lieu à annoncer"}
                </span>

                <span>
                  <CalendarDays size={19} />
                  {formatDate(event.start_date)}
                  {" — "}
                  {formatDate(event.end_date)}
                </span>

              </div>

              <div className="m2-detail-hero-actions">

                <a
                  className="m2-hero-button"
                  href="#appel-communications"
                >
                  <FileText size={18} />
                  Appel à communications
                </a>

                <a
                  className="m2-secondary-hero-button"
                  href="#programme"
                >
                  <CalendarDays size={18} />
                  Programme
                </a>

              </div>

            </div>

            <DetailCountdown
              target={countdownTarget}
              now={now}
              label={countdownLabel}
            />

          </section>


          {/* INDICATEURS SCIENTIFIQUES */}

          <section className="m2-public-stats">

            <DetailStat
              icon={BookOpen}
              value={statistics.themes_count ?? themes.length}
              label="Thématiques scientifiques"
              color="blue"
            />

            <DetailStat
              icon={Users}
              value={statistics.committee_count ?? committee.length}
              label="Membres confirmés"
              color="purple"
            />

            <DetailStat
              icon={Globe}
              value={statistics.external_members_count ?? "—"}
              label="Experts externes"
              color="green"
            />

            <DetailStat
              icon={CalendarDays}
              value={event.duration_days ?? "—"}
              label="Jours de manifestation"
              color="orange"
            />

          </section>


          {/* NAVIGATION INTERNE */}

          <nav
            className="m2-detail-navigation"
            aria-label="Sections de la manifestation"
          >

            <a href="#presentation">
              <Info size={17} />
              Présentation
            </a>

            <a href="#thematiques">
              <BookOpen size={17} />
              Thématiques
            </a>

            <a href="#comite">
              <Users size={17} />
              Comité
            </a>

            <a href="#programme">
              <CalendarDays size={17} />
              Programme
            </a>

            <a href="#dates-cles">
              <Clock size={17} />
              Dates clés
            </a>

          </nav>


          {/* CONTENU PRINCIPAL */}

          <div className="m2-detail-grid">

            <div className="m2-detail-main">


              {/* PRESENTATION */}

              <article id="presentation">

                <SectionTitle
                  icon={Info}
                  title="Présentation"
                  subtitle="Découvrez cette manifestation scientifique"
                />

                <p className="m2-detail-description">

                  {event.description ||
                    "La présentation sera annoncée prochainement."}

                </p>

                <div className="m2-organizer-card">

                  <div className="m2-organizer-avatar">

                    {getInitials(event.organizer_name)}

                  </div>

                  <div>

                    <small>Organisateur scientifique</small>

                    <h3>{event.organizer_name}</h3>

                    <p>{event.institution_name}</p>

                  </div>

                </div>

                <div className="m2-objectives-card">

                  <h3>
                    <Target size={21} />
                    Objectifs scientifiques
                  </h3>

                  <p>
                    {event.objectives || "À annoncer."}
                  </p>

                </div>

              </article>


              {/* THEMATIQUES */}

              <article id="thematiques">

                <SectionTitle
                  icon={BookOpen}
                  title="Thématiques scientifiques"
                  subtitle={`${themes.length} thématique(s)`}
                />

                {themes.length ? (

                  <div className="m2-theme-grid">

                    {themes.map((theme, index) => (

                      <div
                        className="m2-theme-card"
                        key={theme.id}
                      >

                        <div className="m2-theme-card-top">

                          <div className="m2-theme-icon">
                            <BookOpen size={23} />
                          </div>

                          <span>
                            {String(index + 1).padStart(2, "0")}
                          </span>

                        </div>

                        <h3>{theme.name}</h3>

                        <p>
                          {theme.description ||
                            "Thématique scientifique de la manifestation."}
                        </p>

                      </div>

                    ))}

                  </div>

                ) : (

                  <div className="m2-detail-empty">
                    <BookOpen size={30} />
                    <p>Les thématiques seront annoncées prochainement.</p>
                  </div>

                )}

              </article>


              {/* COMITE SCIENTIFIQUE */}

              <article id="comite">

                <SectionTitle
                  icon={Users}
                  title="Comité scientifique"
                  subtitle="Les experts confirmés de la manifestation"
                />

                {committee.length ? (

                  <>

                    <div className="m2-committee-summary">

                      <span>
                        <Users size={17} />
                        {committee.length} membres
                      </span>

                      <span>
                        <Building2 size={17} />
                        {statistics.institutions_count ?? "—"}
                        {" institutions"}
                      </span>

                      <span>
                        <Globe size={17} />
                        {statistics.external_members_count ?? "—"}
                        {" experts externes"}
                      </span>

                    </div>

                    {president ? (

                      <div className="m2-president-section">

                        <h3>Présidence scientifique</h3>

                        <CommitteeCard member={president} />

                      </div>

                    ) : (

                      <div className="m2-detail-notice">

                        <Info size={17} />

                        Présidence scientifique à annoncer.

                      </div>

                    )}

                    {reviewers.length > 0 && (

                      <>

                        <h3 className="m2-reviewers-heading">
                          Membres évaluateurs
                        </h3>

                        <div className="m2-reviewers-grid">

                          {reviewers.map((member, index) => (

                            <CommitteeCard
                              key={`${member.name}-${index}`}
                              member={member}
                            />

                          ))}

                        </div>

                      </>

                    )}

                  </>

                ) : (

                  <div className="m2-detail-empty">

                    <Users size={35} />

                    <h3>Composition à annoncer</h3>

                    <p>
                      Les membres confirmés du comité
                      seront présentés ici.
                    </p>

                  </div>

                )}

              </article>


              {/* PROGRAMME */}

              <article id="programme">

                <SectionTitle
                  icon={CalendarDays}
                  title="Programme scientifique"
                  subtitle="Sessions et activités de la manifestation"
                />

                <div className="m2-detail-empty">

                  <CalendarDays size={38} />

                  <h3>Programme à venir</h3>

                  <p>
                    Le programme scientifique sera
                    publié dès sa disponibilité.
                  </p>

                </div>

              </article>

            </div>


            {/* COLONNE LATERALE */}

            <aside className="m2-detail-sidebar">


              {/* CALENDRIER */}

              <article id="dates-cles">

                <SectionTitle
                  icon={Clock}
                  title="Dates clés"
                  subtitle="Calendrier scientifique"
                />

                <ScientificTimeline
                  event={event}
                  now={now}
                />

              </article>


              {/* APPEL A COMMUNICATIONS */}

              <article id="appel-communications">

                <SectionTitle
                  icon={FileText}
                  title="Appel à communications"
                />

                <div
                  className={`m2-submission-status ${
                    submissionStatus.toLowerCase()
                  }`}
                >

                  <FileText size={17} />

                  {submissionLabels[submissionStatus]}

                </div>

                {submissionStatus !== "NOT_CONFIGURED" && (

                  <div className="m2-call-dates">

                    <div>
                      <small>Ouverture</small>
                      <strong>
                        {formatDate(event.submission_start)}
                      </strong>
                    </div>

                    <div>
                      <small>Date limite</small>
                      <strong>
                        {formatDate(event.submission_deadline)}
                      </strong>
                    </div>

                  </div>

                )}

                {event.submission_instructions && (

                  <div className="m2-submission-instructions">

                    <h3>Instructions aux auteurs</h3>

                    <p>{event.submission_instructions}</p>

                  </div>

                )}

                <button
                  type="button"
                  className="m2-detail-action"
                  disabled
                >

                  <FileText size={18} />

                  Soumettre une communication

                </button>

                <p className="m2-action-help">

                  {submissionStatus === "UPCOMING"
                    ? "Les soumissions ouvriront à la date indiquée."
                    : submissionStatus === "CLOSED"
                      ? "La période de soumission est terminée."
                      : submissionStatus === "NOT_CONFIGURED"
                        ? "Aucun appel à communications n'est configuré."
                        : "Le formulaire de soumission n'est pas encore disponible."}

                </p>

              </article>


              {/* INSCRIPTION */}

              <article id="inscription">

                <SectionTitle
                  icon={Users}
                  title="Participer"
                  subtitle="Inscription à la manifestation"
                />

                <p>
                  Participez aux échanges scientifiques
                  et rencontrez les chercheurs.
                </p>

                <button
                  type="button"
                  className="m2-detail-action"
                  disabled
                >

                  <UserRound size={18} />

                  S'inscrire à la manifestation

                </button>

                <p className="m2-action-help">

                  Le formulaire d'inscription n'est pas
                  encore disponible.

                </p>

              </article>


              {/* PUBLICATION */}

              <div className="m2-publication-info">

                <CheckCircle2 size={22} />

                <div>

                  <strong>Manifestation publiée</strong>

                  <p>
                    Publiée le {formatDate(event.published_at)}
                  </p>

                </div>

              </div>

            </aside>

          </div>


          {/* FOOTER */}

          <footer className="m2-public-footer">

            <div>
              <GraduationCap size={25} />
              <strong>ScienceHub</strong>
            </div>

            <p>
              <Sparkles size={15} />
              Recherche, innovation et collaboration.
            </p>

            <span>
              © {new Date().getFullYear()} ScienceHub
            </span>

          </footer>

        </>

      )}

    </main>
  );
}
