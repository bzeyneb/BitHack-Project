
import { useEffect, useState } from "react";

import ExternalInvitationForm from "./ExternalInvitationForm";

import {
  Users,
  Award,
  UserCheck,
  Mail,
  UserPlus,
  Search,
  Trash2,
  Globe,
  Building2,
  RefreshCw,
  X,
  Clock,
  CheckCircle,
  CalendarDays,
} from "lucide-react";

import {
  getCommitteeMembers,
  getCommitteeCandidates,
  addCommitteeMember,
  updateCommitteeMember,
  deleteCommitteeMember,
  getExternalInvitations,
} from "./api";

import "./M1.css";

const statusLabels = {
  PENDING: "En attente",
  ACCEPTED: "Acceptée",
  DECLINED: "Refusée",
  EXPIRED: "Expirée",
  CANCELLED: "Annulée",
};

function getInvitationStatus(invitation) {
  if (
    invitation.status === "PENDING" &&
    invitation.expires_at &&
    new Date(invitation.expires_at).getTime() <= Date.now()
  ) {
    return "EXPIRED";
  }

  return invitation.status;
}

function formatDate(value) {
  if (!value) return "Non renseignée";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "Non renseignée";

  return date.toLocaleDateString("fr-FR", {
    timeZone: "Africa/Algiers",
    day: "2-digit",
    month: "long",
    year: "numeric",
  });
}

function ScientificCommittee({ events = [] }) {
  const [eventId, setEventId] = useState("");
  const [members, setMembers] = useState([]);
  const [invitations, setInvitations] = useState([]);
  const [candidates, setCandidates] = useState([]);

  const [search, setSearch] = useState("");
  const [memberSearch, setMemberSearch] = useState("");
  const [memberFilter, setMemberFilter] = useState("ALL");

  const [showForm, setShowForm] = useState(false);
  const [showExternalForm, setShowExternalForm] = useState(false);

  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [candidateLoading, setCandidateLoading] = useState(false);

  const [error, setError] = useState("");
  const [invitationError, setInvitationError] = useState("");
  const [success, setSuccess] = useState("");

  const [form, setForm] = useState({
    user: "",
    role: "REVIEWER",
    expertise: "",
  });

  // SELECTION DE LA MANIFESTATION

  useEffect(() => {
    const exists = events.some(
      event => String(event.id) === eventId
    );

    if (!exists) {
      setEventId(
        events.length > 0 ? String(events[0].id) : ""
      );
    }
  }, [events, eventId]);

  // CHARGEMENT DES MEMBRES ET INVITATIONS

  useEffect(() => {
    setMembers([]);
    setInvitations([]);
    setError("");
    setInvitationError("");
    setSuccess("");
    setMemberSearch("");
    setMemberFilter("ALL");

    if (!eventId) return;

    let active = true;

    setLoading(true);

    Promise.allSettled([
      getCommitteeMembers(eventId),
      getExternalInvitations(eventId),
    ]).then(([memberResult, invitationResult]) => {
      if (!active) return;

      if (memberResult.status === "fulfilled") {
        setMembers(memberResult.value);
      } else {
        setError(memberResult.reason.message);
      }

      if (invitationResult.status === "fulfilled") {
        setInvitations(invitationResult.value);
      } else {
        setInvitationError(invitationResult.reason.message);
      }

      setLoading(false);
    });

    return () => {
      active = false;
    };
  }, [eventId]);

  // RECHERCHE DES CHERCHEURS

  useEffect(() => {
    if (!showForm || !eventId) return;

    let active = true;

    setCandidateLoading(true);

    getCommitteeCandidates(eventId, search)
      .then(data => {
        if (active) setCandidates(data);
      })
      .catch(err => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setCandidateLoading(false);
      });

    return () => {
      active = false;
    };
  }, [showForm, eventId, search]);

  // ACTUALISATION

  async function refreshMembers() {
    if (!eventId) return;

    setLoading(true);
    setError("");
    setInvitationError("");

    try {
      const [memberResult, invitationResult] =
        await Promise.allSettled([
          getCommitteeMembers(eventId),
          getExternalInvitations(eventId),
        ]);

      if (memberResult.status === "fulfilled") {
        setMembers(memberResult.value);
      } else {
        setError(memberResult.reason.message);
      }

      if (invitationResult.status === "fulfilled") {
        setInvitations(invitationResult.value);
      } else {
        setInvitationError(invitationResult.reason.message);
      }
    } finally {
      setLoading(false);
    }
  }

  // OUVERTURE DU FORMULAIRE

  function openForm() {
    setForm({
      user: "",
      role: "REVIEWER",
      expertise: "",
    });

    setCandidates([]);
    setSearch("");
    setError("");
    setSuccess("");
    setShowForm(true);
  }

  // AJOUTER UN MEMBRE

  async function handleAdd(e) {
    e.preventDefault();

    if (saving || !form.user) return;

    if (form.role === "PRESIDENT" && presidentReserved) {
      setError("Un président est déjà désigné ou invité.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const member = await addCommitteeMember(
        eventId,
        {
          user: Number(form.user),
          role: form.role,
          expertise: form.expertise.trim(),
        }
      );

      setMembers(previous => [...previous, member]);

      setSuccess(
        "Membre ajouté. Invitation enregistrée en attente."
      );

      setShowForm(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  // MODIFIER LE ROLE

  async function changeRole(member, role) {
    if (
      saving ||
      member.role === role ||
      member.invitation_status === "ACCEPTED"
    ) return;

    if (role === "PRESIDENT" && presidentReserved) {
      setError("Un président est déjà désigné ou invité.");
      return;
    }

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      const updated = await updateCommitteeMember(
        eventId,
        member.id,
        { role }
      );

      setMembers(previous =>
        previous.map(item =>
          item.id === member.id ? updated : item
        )
      );

      setSuccess("Rôle modifié avec succès.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  // RETIRER UN MEMBRE

  async function removeMember(member) {
    if (
      saving ||
      member.invitation_status === "ACCEPTED"
    ) return;

    if (!window.confirm(
      `Retirer ${member.full_name} du comité ?`
    )) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {
      await deleteCommitteeMember(eventId, member.id);

      setMembers(previous =>
        previous.filter(item => item.id !== member.id)
      );

      setSuccess("Membre retiré du comité.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  // STATISTIQUES REELLES

  const president = members.filter(
    member => member.role === "PRESIDENT"
  ).length;

  const reviewers = members.filter(
    member => member.role === "REVIEWER"
  ).length;

  const accepted = members.filter(
    member => member.invitation_status === "ACCEPTED"
  ).length;

  const pending = members.filter(
    member => member.invitation_status === "PENDING"
  ).length;

  const external = members.filter(
    member => member.is_external
  ).length;

  const pendingExternal = invitations.filter(
    invitation => getInvitationStatus(invitation) === "PENDING"
  ).length;

  const acceptedExternal = invitations.filter(
    invitation => invitation.status === "ACCEPTED"
  ).length;

  const expiredExternal = invitations.filter(
    invitation => getInvitationStatus(invitation) === "EXPIRED"
  ).length;

  const presidentReserved =
    president > 0 ||
    invitations.some(
      invitation =>
        invitation.role === "PRESIDENT" &&
        getInvitationStatus(invitation) === "PENDING"
    );

  const stats = [
    {
      label: "Total membres",
      value: members.length,
      Icon: Users,
    },
    {
      label: "Président",
      value: president,
      Icon: Award,
    },
    {
      label: "Évaluateurs",
      value: reviewers,
      Icon: UserCheck,
    },
    {
      label: "Acceptés",
      value: accepted,
      Icon: CheckCircle,
    },
    {
      label: "En attente",
      value: pending,
      Icon: Mail,
    },
    {
      label: "Externes",
      value: external,
      Icon: Globe,
    },
  ];

  // RECHERCHE ET FILTRAGE

  const filteredMembers = members.filter(member => {
    const query = memberSearch.trim().toLowerCase();

    const text = [
      member.full_name,
      member.email,
      member.affiliation_name,
      member.expertise,
    ].filter(Boolean).join(" ").toLowerCase();

    const matchesSearch = text.includes(query);

    let matchesFilter = true;

    if (memberFilter === "INTERNAL") {
      matchesFilter = !member.is_external;
    } else if (memberFilter === "EXTERNAL") {
      matchesFilter = member.is_external;
    } else if (memberFilter !== "ALL") {
      matchesFilter =
        member.invitation_status === memberFilter;
    }

    return matchesSearch && matchesFilter;
  });

  return (
    <section className="committee-page">

      {/* EN-TETE */}

      <div className="committee-header">
        <div>
          <span>ESPACE ORGANISATEUR</span>
          <h2>Comité scientifique</h2>
          <p>
            Constituez votre équipe d'experts
            et gérez les invitations.
          </p>
        </div>

        <Users size={55} />
      </div>

      {/* SELECTION */}

      <div className="committee-selection">

        <label>Manifestation scientifique</label>

        <select
          value={eventId}
          disabled={
            saving ||
            loading ||
            showForm ||
            showExternalForm
          }
          onChange={e => setEventId(e.target.value)}
        >
          <option value="">
            Sélectionner une manifestation
          </option>

          {events.map(event => (
            <option key={event.id} value={event.id}>
              {event.title} — {event.status}
            </option>
          ))}
        </select>

      </div>

      {!eventId && (
        <div className="committee-empty">
          Créez une manifestation pour constituer son comité.
        </div>
      )}

      {eventId && (
        <>

          {/* STATISTIQUES */}

          {!loading && !error && (
            <div className="committee-stats">
              {stats.map(({ label, value, Icon }) => (
                <div className="committee-stat" key={label}>

                  <div className="committee-stat-icon">
                    <Icon size={23} />
                  </div>

                  <strong>{value}</strong>
                  <span>{label}</span>

                </div>
              ))}
            </div>
          )}

          {/* MESSAGES */}

          {error && (
            <div className="committee-error" role="alert">
              {error}
            </div>
          )}

          {success && (
            <div className="committee-success" role="status">
              {success}
            </div>
          )}

          {/* COMPOSITION DU COMITE */}

          <div className="committee-panel">

            <div className="committee-toolbar">

              <div>
                <h3>Composition du comité</h3>
                <p>Gestion des membres scientifiques</p>
              </div>

              <div className="committee-actions">

                <button
                  type="button"
                  className="committee-secondary"
                  onClick={refreshMembers}
                  disabled={loading || saving}
                >
                  <RefreshCw size={17} />
                  Actualiser
                </button>

                <button
                  type="button"
                  className="committee-primary"
                  onClick={openForm}
                  disabled={
                    loading || saving ||
                    showForm || showExternalForm
                  }
                >
                  <UserPlus size={18} />
                  Ajouter un membre
                </button>

                <button
                  type="button"
                  className="external-invite-button"
                  disabled={
                    loading || saving ||
                    showForm || showExternalForm
                  }
                  onClick={() => {
                    setError("");
                    setSuccess("");
                    setShowExternalForm(true);
                  }}
                >
                  <Globe size={18} />
                  Inviter un expert externe
                </button>

              </div>

            </div>

            {/* FILTRES */}

            <div className="committee-member-filters">

              <div className="committee-search">
                <Search size={18} />

                <input
                  type="search"
                  placeholder="Rechercher un membre..."
                  value={memberSearch}
                  onChange={e => setMemberSearch(e.target.value)}
                />
              </div>

              <select
                value={memberFilter}
                onChange={e => setMemberFilter(e.target.value)}
              >
                <option value="ALL">Tous les membres</option>
                <option value="INTERNAL">Internes</option>
                <option value="EXTERNAL">Externes</option>
                <option value="PENDING">En attente</option>
                <option value="ACCEPTED">Acceptés</option>
                <option value="DECLINED">Refusés</option>
              </select>

            </div>

            {/* CARTES DES MEMBRES */}

            {loading ? (
              <div className="committee-empty">
                Chargement des membres...
              </div>
            ) : error && members.length === 0 ? (
              <div className="committee-empty">
                Impossible d'afficher les membres.
                Cliquez sur Actualiser.
              </div>
            ) : members.length === 0 ? (
              <div className="committee-empty">

                <Users size={45} />
                <h3>Aucun membre pour le moment</h3>

                <p>
                  Ajoutez un président et des évaluateurs.
                </p>

              </div>
            ) : filteredMembers.length === 0 ? (
              <div className="committee-empty">
                Aucun membre ne correspond à votre recherche.
              </div>
            ) : (

              <div className="committee-member-grid">

                {filteredMembers.map(member => (

                  <article
                    className="committee-member-card"
                    key={member.id}
                  >

                    <div className="committee-member-top">

                      <div className="committee-person">

                        <div className="committee-avatar">
                          {(member.full_name || "?")
                            .trim()
                            .split(/\s+/)
                            .slice(0, 2)
                            .map(name => name.charAt(0).toUpperCase())
                            .join("")}
                        </div>

                        <div>
                          <strong>{member.full_name}</strong>
                          <small>{member.email}</small>
                        </div>

                      </div>

                      <span
                        className={`committee-status ${
                          member.invitation_status.toLowerCase()
                        }`}
                      >
                        {statusLabels[member.invitation_status]}
                      </span>

                    </div>

                    <div className="committee-member-body">

                      <div className="committee-member-field">

                        <small>Institution</small>

                        <div className="committee-affiliation">

                          {member.is_external
                            ? <Globe size={17} />
                            : <Building2 size={17} />}

                          {member.affiliation_name}

                        </div>

                      </div>

                      <div className="committee-member-field">

                        <small>Type de membre</small>

                        <strong>
                          {member.is_external
                            ? "Chercheur externe"
                            : "Chercheur interne"}
                        </strong>

                      </div>

                      <div className="committee-member-field">

                        <small>Expertise</small>

                        <strong>
                          {member.expertise || "Non renseignée"}
                        </strong>

                      </div>

                      <div className="committee-member-field">

                        <small>Rôle scientifique</small>

                        <select
                          value={member.role}
                          disabled={
                            saving ||
                            member.invitation_status === "ACCEPTED"
                          }
                          onChange={e =>
                            changeRole(member, e.target.value)
                          }
                        >
                          <option
                            value="PRESIDENT"
                            disabled={
                              presidentReserved &&
                              member.role !== "PRESIDENT"
                            }
                          >
                            Président
                          </option>

                          <option value="REVIEWER">
                            Évaluateur
                          </option>

                        </select>

                      </div>

                    </div>

                    <div className="committee-member-footer">

                      <span>
                        <CalendarDays size={15} />
                        Invité le {formatDate(member.invited_at)}
                      </span>

                      <button
                        type="button"
                        className="committee-delete"
                        title="Retirer le membre"
                        aria-label={`Retirer ${member.full_name}`}
                        disabled={
                          saving ||
                          member.invitation_status === "ACCEPTED"
                        }
                        onClick={() => removeMember(member)}
                      >
                        <Trash2 size={18} />
                      </button>

                    </div>

                  </article>

                ))}

              </div>

            )}

          </div>

          {/* INVITATIONS EXTERNES */}

          <div className="committee-panel committee-external-panel">

            <div className="committee-toolbar">

              <div>
                <h3>Suivi des invitations externes</h3>
                <p>
                  Consultez l'état des invitations
                  adressées aux experts externes.
                </p>
              </div>

              <Globe size={26} />

            </div>

            {invitationError ? (

              <div className="committee-error" role="alert">
                Impossible de charger les invitations :
                {" "}{invitationError}
              </div>

            ) : loading ? (

              <div className="committee-empty">
                Chargement des invitations...
              </div>

            ) : (
              <>

                <div className="committee-invitation-stats">

                  <div>
                    <Clock size={21} />
                    <strong>{pendingExternal}</strong>
                    <span>En attente</span>
                  </div>

                  <div>
                    <CheckCircle size={21} />
                    <strong>{acceptedExternal}</strong>
                    <span>Acceptées</span>
                  </div>

                  <div>
                    <CalendarDays size={21} />
                    <strong>{expiredExternal}</strong>
                    <span>Expirées</span>
                  </div>

                </div>

                {invitations.length === 0 ? (

                  <div className="committee-empty">

                    <Mail size={40} />
                    <h3>Aucune invitation externe</h3>

                    <p>
                      Les invitations enregistrées
                      apparaîtront ici.
                    </p>

                  </div>

                ) : (

                  <div className="committee-invitation-list">

                    {invitations.map(invitation => {

                      const status =
                        getInvitationStatus(invitation);

                      return (

                        <article
                          className="committee-invitation-card"
                          key={invitation.id}
                        >

                          <div className="committee-member-top">

                            <div className="committee-person">

                              <div className="committee-avatar">
                                <Globe size={21} />
                              </div>

                              <div>
                                <strong>
                                  {invitation.first_name}
                                  {" "}
                                  {invitation.last_name}
                                </strong>

                                <small>{invitation.email}</small>
                              </div>

                            </div>

                            <span
                              className={`committee-status ${
                                status.toLowerCase()
                              }`}
                            >
                              {statusLabels[status] || status}
                            </span>

                          </div>

                          <div className="committee-member-body">

                            <div className="committee-member-field">
                              <small>Institution</small>
                              <strong>
                                {invitation.institution_name}
                              </strong>
                            </div>

                            <div className="committee-member-field">
                              <small>Pays</small>
                              <strong>{invitation.country}</strong>
                            </div>

                            <div className="committee-member-field">
                              <small>Rôle</small>
                              <strong>
                                {invitation.role === "PRESIDENT"
                                  ? "Président"
                                  : "Évaluateur"}
                              </strong>
                            </div>

                            <div className="committee-member-field">
                              <small>Date d'invitation</small>
                              <strong>
                                {formatDate(invitation.created_at)}
                              </strong>
                            </div>

                            <div className="committee-member-field">
                              <small>Date d'expiration</small>
                              <strong>
                                {formatDate(invitation.expires_at)}
                              </strong>
                            </div>

                          </div>

                        </article>

                      );
                    })}

                  </div>

                )}

              </>
            )}

          </div>

        </>
      )}

      {/* FORMULAIRE MEMBRE INTERNE */}

      {showForm && (

        <div className="committee-overlay">

          <form
            className="committee-modal"
            onSubmit={handleAdd}
          >

            <div className="committee-modal-header">

              <h3>Ajouter un membre</h3>

              <button
                type="button"
                disabled={saving}
                aria-label="Fermer"
                onClick={() => setShowForm(false)}
              >
                <X size={22} />
              </button>

            </div>

            <label>Rechercher un chercheur</label>

            <div className="committee-search">

              <Search size={18} />

              <input
                placeholder="Nom ou institution..."
                value={search}
                disabled={saving}
                onChange={e => {
                  setSearch(e.target.value);
                  setForm(previous => ({
                    ...previous,
                    user: "",
                  }));
                }}
              />

            </div>

            <label>Chercheur *</label>

            <select
              required
              value={form.user}
              disabled={saving || candidateLoading}
              onChange={e => setForm({
                ...form,
                user: e.target.value,
              })}
            >

              <option value="">
                Sélectionner un chercheur
              </option>

              {candidates.map(candidate => (

                <option
                  key={candidate.id}
                  value={candidate.id}
                >
                  {candidate.full_name}
                  {" — "}
                  {candidate.institution}
                  {candidate.is_external ? " (Externe)" : ""}
                </option>

              ))}

            </select>

            {candidateLoading ? (
              <small>Recherche en cours...</small>
            ) : candidates.length === 0 && (
              <small>Aucun chercheur disponible.</small>
            )}

            <label>Rôle scientifique *</label>

            <select
              value={form.role}
              disabled={saving}
              onChange={e => setForm({
                ...form,
                role: e.target.value,
              })}
            >

              <option value="REVIEWER">
                Évaluateur
              </option>

              <option
                value="PRESIDENT"
                disabled={presidentReserved}
              >
                Président
              </option>

            </select>

            <label>Domaine d'expertise</label>

            <textarea
              rows={4}
              placeholder="IA, cybersécurité, réseaux..."
              value={form.expertise}
              disabled={saving}
              onChange={e => setForm({
                ...form,
                expertise: e.target.value,
              })}
            />

            <div className="committee-info">

              <Mail size={20} />

              <span>
                Une invitation sera enregistrée
                avec le statut En attente.
              </span>

            </div>

            {error && (
              <div className="committee-error" role="alert">
                {error}
              </div>
            )}

            <div className="committee-actions">

              <button
                type="button"
                className="committee-secondary"
                disabled={saving}
                onClick={() => setShowForm(false)}
              >
                Annuler
              </button>

              <button
                type="submit"
                className="committee-primary"
                disabled={
                  saving ||
                  candidateLoading ||
                  !form.user
                }
              >
                <UserPlus size={18} />

                {saving
                  ? "Enregistrement..."
                  : "Ajouter le membre"}

              </button>

            </div>

          </form>

        </div>

      )}

      {/* INVITATION EXTERNE */}

      {showExternalForm && (

        <ExternalInvitationForm
          eventId={eventId}
          onClose={() => setShowExternalForm(false)}
          onSuccess={async response => {
            setShowExternalForm(false);

            setSuccess(
              response.email_sent === false
                ? "Invitation enregistrée, mais l'envoi de l'email a échoué."
                : response.message || "Invitation enregistrée."
            );

            await refreshMembers();
          }}
        />

      )}

    </section>
  );
}

export default ScientificCommittee;
