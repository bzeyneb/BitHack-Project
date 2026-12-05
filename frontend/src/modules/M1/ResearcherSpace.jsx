
import { useEffect, useState } from "react";
import {
    Mail,
    CheckCircle,
    XCircle,
    Clock,
    CalendarDays,
    MapPin,
    Award,
    Users,
    RefreshCw,
    Building2
} from "lucide-react";

import {
    getInvitations,
    decideInvitation
} from "./api";

import "./M1.css";

export default function ResearcherSpace({ user }) {

    const [invitations, setInvitations] = useState([]);
    const [loading, setLoading] = useState(true);
    const [processing, setProcessing] = useState(null);
    const [error, setError] = useState("");
    const [success, setSuccess] = useState("");
    const [filter, setFilter] = useState("ALL");

    async function loadInvitations() {

        setLoading(true);
        setError("");

        try {
            const data = await getInvitations();
            setInvitations(data);
        } catch (err) {
            setError(err.message);
        } finally {
            setLoading(false);
        }
    }


useEffect(() => {
    let active = true;

    async function fetchInitialInvitations() {
        try {
            const data = await getInvitations();

            if (active) {
                setInvitations(data);
            }

        } catch (err) {
            if (active) {
                setError(err.message);
            }

        } finally {
            if (active) {
                setLoading(false);
            }
        }
    }

    fetchInitialInvitations();

    return () => {
        active = false;
    };
}, []);


    async function handleDecision(id, decision) {

        const message = decision === "ACCEPTED"
            ? "Confirmer votre participation au comité ?"
            : "Voulez-vous refuser cette invitation ?";

        if (!window.confirm(message)) return;

        setProcessing(id);
        setError("");
        setSuccess("");

        try {

            const response = await decideInvitation(
                id,
                decision
            );

            setInvitations(previous =>
                previous.map(invitation =>
                    invitation.id === id
                        ? response.invitation
                        : invitation
                )
            );

            setSuccess(response.message);

        } catch (err) {

            setError(err.message);

        } finally {

            setProcessing(null);
        }
    }

    const pending = invitations.filter(
        i => i.invitation_status === "PENDING"
    ).length;

    const accepted = invitations.filter(
        i => i.invitation_status === "ACCEPTED"
    ).length;

    const declined = invitations.filter(
        i => i.invitation_status === "DECLINED"
    ).length;

    const filteredInvitations = invitations.filter(
        i => filter === "ALL"
            || i.invitation_status === filter
    );

    const statusLabels = {
        PENDING: "En attente",
        ACCEPTED: "Acceptée",
        DECLINED: "Refusée"
    };

    function formatDate(date) {

        if (!date) return "À déterminer";

        return new Date(date).toLocaleDateString(
            "fr-FR",
            {
                day: "numeric",
                month: "long",
                year: "numeric",
                timeZone: "Africa/Algiers"
            }
        );
    }

    return (

        <section className="researcher-space">

            <header className="researcher-hero">

                <div className="researcher-hero-icon">
                    <Award size={36} />
                </div>

                <div>
                    <span>CHINGUETT — ESPACE SCIENTIFIQUE</span>

                    <h1>
                        Bienvenue, {user?.full_name || "Chercheur"}
                    </h1>

                    <p>
                        Gérez vos invitations et participez
                        aux manifestations scientifiques.
                    </p>

                    <div className="researcher-profile">
                        <Building2 size={16} />

                        {user?.institution || "Institution non renseignée"}

                        <span>
                            {user?.is_external
                                ? "Chercheur externe"
                                : "Chercheur interne"}
                        </span>
                    </div>
                </div>

            </header>

            <section className="researcher-stats">

                <div className="researcher-stat">
                    <Mail color="#2563eb" />
                    <strong>{invitations.length}</strong>
                    <span>Total des invitations</span>
                </div>

                <div className="researcher-stat">
                    <Clock color="#d97706" />
                    <strong>{pending}</strong>
                    <span>En attente</span>
                </div>

                <div className="researcher-stat">
                    <CheckCircle color="#16a34a" />
                    <strong>{accepted}</strong>
                    <span>Acceptées</span>
                </div>

                <div className="researcher-stat">
                    <XCircle color="#dc2626" />
                    <strong>{declined}</strong>
                    <span>Refusées</span>
                </div>

            </section>

            {pending > 0 && (

                <div className="researcher-alert">
                    <Mail size={24} />

                    <div>
                        <strong>
                            Vous avez {pending} invitation(s)
                            en attente.
                        </strong>

                        <p>
                            Consultez les informations scientifiques
                            avant de confirmer votre participation.
                        </p>
                    </div>
                </div>

            )}

            {error && (
                <div className="researcher-error" role="alert">
                    {error}
                </div>
            )}

            {success && (
                <div className="researcher-success" role="status">
                    {success}
                </div>
            )}

            <section className="researcher-panel">

                <div className="researcher-toolbar">

                    <div>
                        <h2>Mes invitations scientifiques</h2>
                        <p>Suivez vos participations aux comités.</p>
                    </div>

                    <button
                        onClick={loadInvitations}
                        disabled={loading || processing !== null}
                    >
                        <RefreshCw size={17} />
                        Actualiser
                    </button>

                </div>

                <div className="researcher-filters">

                    {[
                        ["ALL", "Toutes"],
                        ["PENDING", "En attente"],
                        ["ACCEPTED", "Acceptées"],
                        ["DECLINED", "Refusées"]
                    ].map(([value, label]) => (

                        <button
                            key={value}
                            className={filter === value ? "active" : ""}
                            onClick={() => setFilter(value)}
                        >
                            {label}
                        </button>

                    ))}

                </div>

                {loading ? (

                    <p className="researcher-empty">
                        Chargement des invitations...
                    </p>

                ) : filteredInvitations.length === 0 ? (

                    <div className="researcher-empty">
                        <Mail size={44} />
                        <h3>Aucune invitation</h3>
                        <p>Aucune invitation dans cette catégorie.</p>
                    </div>

                ) : (

                    <div className="researcher-grid">

                        {filteredInvitations.map(invitation => (

                            <article
                                className="researcher-card"
                                key={invitation.id}
                            >

                                <div className="researcher-card-top">

                                    <Mail size={25} color="#2563eb" />

                                    <span className={
                                        `researcher-status ${
                                            invitation.invitation_status.toLowerCase()
                                        }`
                                    }>
                                        {statusLabels[
                                            invitation.invitation_status
                                        ]}
                                    </span>

                                </div>

                                <h3>{invitation.event_title}</h3>

                                <div className="researcher-details">

                                    <p>
                                        <Users size={17} />
                                        {invitation.organizer_name}
                                    </p>

                                    <p>
                                        <MapPin size={17} />
                                        {invitation.event_location
                                            || "Lieu à déterminer"}
                                    </p>

                                    <p>
                                        <CalendarDays size={17} />
                                        {formatDate(invitation.start_date)}
                                    </p>

                                    <p>
                                        <Award size={17} />
                                        {invitation.role === "PRESIDENT"
                                            ? "Président du comité"
                                            : "Évaluateur scientifique"}
                                    </p>

                                </div>

                                <div className="researcher-expertise">

                                    <strong>Domaine d'expertise</strong>

                                    <p>
                                        {invitation.expertise
                                            || "Non précisé"}
                                    </p>

                                </div>

                                <small>
                                    Invitation reçue le {
                                        formatDate(invitation.invited_at)
                                    }
                                </small>

                                {invitation.invitation_status === "PENDING" && (

                                    <div className="researcher-actions">

                                        <button
                                            className="researcher-decline"
                                            disabled={processing !== null}
                                            onClick={() =>
                                                handleDecision(
                                                    invitation.id,
                                                    "DECLINED"
                                                )
                                            }
                                        >
                                            <XCircle size={18} />
                                            Refuser
                                        </button>

                                        <button
                                            className="researcher-accept"
                                            disabled={processing !== null}
                                            onClick={() =>
                                                handleDecision(
                                                    invitation.id,
                                                    "ACCEPTED"
                                                )
                                            }
                                        >
                                            <CheckCircle size={18} />
                                            {processing === invitation.id
                                                ? "Traitement..."
                                                : "Accepter"}
                                        </button>

                                    </div>

                                )}

                                {invitation.invitation_status === "ACCEPTED" && (

                                    <div className="researcher-confirmed">

                                        <CheckCircle size={20} />

                                        <div>
                                            <strong>Participation confirmée</strong>

                                            <p>
                                                Acceptée le {
                                                    formatDate(invitation.accepted_at)
                                                }
                                            </p>
                                        </div>

                                    </div>

                                )}

                            </article>

                        ))}

                    </div>

                )}

            </section>

        </section>
    );
}
