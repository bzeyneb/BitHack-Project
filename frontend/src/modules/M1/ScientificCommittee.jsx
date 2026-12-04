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
} from "lucide-react";

import {
  getCommitteeMembers,
  getCommitteeCandidates,
  addCommitteeMember,
  updateCommitteeMember,
  deleteCommitteeMember,
} from "./api";

import "./M1.css";


function ScientificCommittee({ events = [] }) {
  const [selectedEventId, setEventId] = useState("");

  const eventId = events.some(
    event => String(event.id) === selectedEventId
  )
    ? selectedEventId
    : String(events[0]?.id ?? "");

  return (
    <CommitteeContent
      key={eventId}
      events={events}
      eventId={eventId}
      setEventId={setEventId}
    />
  );
}

function CommitteeContent({
  events,
  eventId,
  setEventId,
}) {

  const [members, setMembers] = useState([]);
  const [candidates, setCandidates] = useState([]);

  const [search, setSearch] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [showExternalForm, setShowExternalForm] = useState(false);
  const [loading, setLoading] = useState(Boolean(eventId));
  const [saving, setSaving] = useState(false);

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [form, setForm] = useState({
    user: "",
    role: "REVIEWER",
    expertise: "",
  });




// Charger les membres
useEffect(() => {
  if (!eventId) return;

  let active = true;

  getCommitteeMembers(eventId)
    .then(data => {
      if (active) {
        setMembers(data);
      }
    })
    .catch(err => {
      if (active) {
        setError(err.message);
      }
    })
    .finally(() => {
      if (active) {
        setLoading(false);
      }
    });

  return () => {
    active = false;
  };
}, [eventId]);

  // Rechercher les chercheurs
  useEffect(() => {

    if (!showForm || !eventId) return;

    let active = true;

    getCommitteeCandidates(eventId, search)
      .then(data => {
        if (active) setCandidates(data);
      })
      .catch(err => {
        if (active) setError(err.message);
      });

    return () => {
      active = false;
    };

  }, [showForm, eventId, search]);

  async function refreshMembers() {

    if (!eventId) return;

    setLoading(true);
    setError("");

    try {
      const data = await getCommitteeMembers(eventId);
      setMembers(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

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

  async function handleAdd(e) {

    e.preventDefault();

    if (saving || !form.user) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {

      const member = await addCommitteeMember(
        eventId,
        {
          user: Number(form.user),
          role: form.role,
          expertise: form.expertise,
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

  async function changeRole(member, role) {

    if (saving || member.role === role) return;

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

  async function removeMember(member) {

    if (saving) return;

    if (!window.confirm(
      `Retirer ${member.full_name} du comité ?`
    )) return;

    setSaving(true);
    setError("");
    setSuccess("");

    try {

      await deleteCommitteeMember(
        eventId,
        member.id
      );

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

  const president = members.filter(
    member => member.role === "PRESIDENT"
  ).length;

  const reviewers = members.filter(
    member => member.role === "REVIEWER"
  ).length;

  const pending = members.filter(
    member => member.invitation_status === "PENDING"
  ).length;

  const external = members.filter(
    member => member.is_external
  ).length;

  const stats = [
    { label: "Total membres", value: members.length, Icon: Users },
    { label: "Président", value: president, Icon: Award },
    { label: "Évaluateurs", value: reviewers, Icon: UserCheck },
    { label: "En attente", value: pending, Icon: Mail },
    { label: "Externes", value: external, Icon: Globe },
  ];

  const statusLabels = {
    PENDING: "En attente",
    ACCEPTED: "Acceptée",
    DECLINED: "Refusée",
  };

  return (

    <section className="committee-page">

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

      <div className="committee-selection">

        <label>Manifestation scientifique</label>

        <select
          value={eventId}
          disabled={saving || loading || showForm || showExternalForm}
          onChange={e => {
            setEventId(e.target.value);
            setSuccess("");
          }}
        >

          <option value="">
            Sélectionner une manifestation
          </option>

          {events.map(event => (
            <option key={event.id} value={event.id}>
              {event.title}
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

          {error && (
            <div className="committee-error" role="alert">
              {error}
            </div>
          )}

          {success && (
            <div className="committee-success">
              {success}
            </div>
          )}

          <div className="committee-panel">

            <div className="committee-toolbar">

              <div>
                <h3>Composition du comité</h3>
                <p>Gestion des membres scientifiques</p>
              </div>

              <div className="committee-actions">

                <button
                  className="committee-secondary"
                  onClick={refreshMembers}
                  disabled={loading || saving}
                >
                  <RefreshCw size={17} />
                  Actualiser
                </button>

                <button
                  className="committee-primary"
                  onClick={openForm}
                  disabled={loading || saving}
                >
                  <UserPlus size={18} />
                  Ajouter un membre
                </button>

                <button
                  type="button"
                  className="external-invite-button"
                  disabled={!eventId || loading || saving || showForm || showExternalForm}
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

            {loading ? (

              <div className="committee-empty">
                Chargement des membres...
              </div>

            ) : members.length === 0 ? (

              <div className="committee-empty">

                <Users size={45} />

                <h3>Aucun membre pour le moment</h3>

                <p>
                  Ajoutez un président et des évaluateurs
                  à cette manifestation.
                </p>

              </div>

            ) : (

              <div className="committee-table-wrapper">

                <table className="committee-table">

                  <thead>
                    <tr>
                      <th>Membre</th>
                      <th>Institution</th>
                      <th>Rôle</th>
                      <th>Expertise</th>
                      <th>Invitation</th>
                      <th>Action</th>
                    </tr>
                  </thead>

                  <tbody>

                    {members.map(member => (

                      <tr key={member.id}>

                        <td>

                          <div className="committee-person">

                            <div className="committee-avatar">
                              {member.full_name
                                ?.slice(0, 2)
                                .toUpperCase()}
                            </div>

                            <div>
                              <strong>{member.full_name}</strong>
                              <small>{member.email}</small>
                            </div>

                          </div>

                        </td>

                        <td>

                          <div className="committee-affiliation">

                            {member.is_external
                              ? <Globe size={16} />
                              : <Building2 size={16} />}

                            {member.affiliation_name}

                          </div>

                          <small>
                            {member.is_external
                              ? "Externe"
                              : "Interne"}
                          </small>

                        </td>

                        <td>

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

                            <option value="PRESIDENT">
                              Président
                            </option>

                            <option value="REVIEWER">
                              Évaluateur
                            </option>

                          </select>

                        </td>

                        <td>
                          {member.expertise || "Non renseignée"}
                        </td>

                        <td>

                          <span className={
                            `committee-status ${
                              member.invitation_status.toLowerCase()
                            }`
                          }>

                            {statusLabels[member.invitation_status]}

                          </span>

                        </td>

                        <td>

                          <button
                            className="committee-delete"
                            title="Retirer le membre"
                            disabled={
                              saving ||
                              member.invitation_status === "ACCEPTED"
                            }
                            onClick={() => removeMember(member)}
                          >
                            <Trash2 size={18} />
                          </button>

                        </td>

                      </tr>

                    ))}

                  </tbody>

                </table>

              </div>

            )}

          </div>

        </>

      )}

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
                onChange={e => setSearch(e.target.value)}
              />

            </div>

            <label>Chercheur *</label>

            <select
              required
              value={form.user}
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

            {candidates.length === 0 && (
              <small>Aucun chercheur disponible.</small>
            )}

            <label>Rôle scientifique *</label>

            <select
              value={form.role}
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
                disabled={president > 0}
              >
                Président
              </option>

            </select>

            <label>Domaine d'expertise</label>

            <textarea
              rows={4}
              placeholder="IA, cybersécurité, réseaux..."
              value={form.expertise}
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
              <div className="committee-error">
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
                disabled={saving || !form.user}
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

      {showExternalForm && (
        <ExternalInvitationForm
          eventId={eventId}
          onClose={() => setShowExternalForm(false)}
          onSuccess={(response) => {
            setError("");
            setSuccess(response.message);
          }}
        />
      )}

    </section>

  );
}

export default ScientificCommittee;
