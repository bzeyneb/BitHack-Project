
import { useEffect, useState } from "react";
import {
  ShieldCheck,
  GraduationCap,
  CheckCircle,
  Lock,
  Globe,
  CalendarDays,
  Copy,
} from "lucide-react";

import {
  getInvitationDetails,
  activateExternalAccount,
} from "./api";

import "./M1.css";

export default function ActivateAccount({ token }) {
  const [invitation, setInvitation] = useState(null);
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  useEffect(() => {
    let active = true;

    getInvitationDetails(token)
      .then((data) => {
        if (active) setInvitation(data);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [token]);

  async function handleSubmit(e) {
    e.preventDefault();

    if (saving) return;

    setError("");

    if (password !== confirmPassword) {
      setError("Les mots de passe ne correspondent pas.");
      return;
    }

    setSaving(true);

    try {
      const response = await activateExternalAccount({
        token,
        password,
        confirm_password: confirmPassword,
      });

      setResult(response);
      setPassword("");
      setConfirmPassword("");

    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  function goToLogin() {
    window.location.replace("/");
  }

  return (
    <div className="activation-page">
      <div className="activation-card">

        <div className="activation-brand">
          <GraduationCap size={35} />
          <h2>ScienceHub</h2>
        </div>

        {loading ? (
          <p>Vérification de votre invitation...</p>

        ) : result ? (

          <div className="activation-success">

            <CheckCircle size={65} />

            <h1>Bienvenue dans le comité !</h1>

            <p>
              Votre compte a été activé et votre
              participation est confirmée.
            </p>

            <div className="activation-details">
              <strong>{result.full_name}</strong>
              <p>{result.event_title}</p>
            </div>

            <label>Votre identifiant de connexion</label>

            <div className="activation-username">
              <input
                value={result.username}
                readOnly
              />

              <button
                type="button"
                title="Copier l'identifiant"
                onClick={() =>
                  navigator.clipboard.writeText(
                    result.username
                  ).catch(() =>
                    setError("Copiez manuellement votre identifiant.")
                  )
                }
              >
                <Copy size={18} />
              </button>
            </div>

            <p>
              Conservez cet identifiant pour vos
              prochaines connexions.
            </p>

            {error && (
              <div className="external-error">
                {error}
              </div>
            )}

            <button
              className="activation-button"
              onClick={goToLogin}
            >
              Accéder à mon espace chercheur
            </button>

          </div>

        ) : !invitation ? (

          <>
            <h1>Invitation indisponible</h1>

            <div className="external-error">
              {error || "Ce lien n'est plus valide."}
            </div>

            <button
              className="activation-button"
              onClick={goToLogin}
            >
              Retour à la connexion
            </button>
          </>

        ) : (

          <>
            <div className="activation-icon">
              <ShieldCheck size={32} />
            </div>

            <h1>Votre invitation scientifique</h1>

            <p>
              Bonjour {invitation.first_name}{" "}
              {invitation.last_name},
              vous êtes invité à rejoindre un comité
              scientifique.
            </p>

            <div className="activation-details">

              <div>
                <CalendarDays size={20} />
                <strong>{invitation.event_title}</strong>
              </div>

              <div>
                <Globe size={20} />
                {invitation.institution}
                {" — "}
                {invitation.country}
              </div>

              <div>
                <GraduationCap size={20} />

                {invitation.role === "PRESIDENT"
                  ? "Président du comité"
                  : "Évaluateur scientifique"}
              </div>

            </div>

            {error && (
              <div className="external-error">
                {error}
              </div>
            )}

            <form onSubmit={handleSubmit}>

              <label>
                Adresse e-mail

                <input
                  type="email"
                  value={invitation.email}
                  readOnly
                />
              </label>

              <label>
                Créer votre mot de passe

                <input
                  type="password"
                  autoComplete="new-password"
                  value={password}
                  onChange={(e) =>
                    setPassword(e.target.value)
                  }
                  minLength={8}
                  maxLength={128}
                  placeholder="Minimum 8 caractères"
                  required
                />
              </label>

              <label>
                Confirmer le mot de passe

                <input
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) =>
                    setConfirmPassword(e.target.value)
                  }
                  maxLength={128}
                  required
                />
              </label>

              <div className="external-info">
                <Lock size={20} />

                <span>
                  En activant votre compte, vous acceptez
                  de rejoindre le comité scientifique de
                  cette manifestation.
                </span>
              </div>

              <button
                type="submit"
                className="activation-button"
                disabled={saving}
              >
                {saving
                  ? "Activation en cours..."
                  : "Accepter et activer mon compte"}
              </button>

            </form>
          </>
        )}
      </div>
    </div>
  );
}
