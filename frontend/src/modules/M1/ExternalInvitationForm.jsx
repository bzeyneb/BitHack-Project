
import { useState } from "react";
import { Globe, Send, X, Mail } from "lucide-react";
import { inviteExternalResearcher } from "./api";
import "./M1.css";

export default function ExternalInvitationForm({
  eventId,
  onClose,
  onSuccess,
}) {
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    email: "",
    institution_name: "",
    country: "",
    expertise: "",
    role: "REVIEWER",
  });

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  function handleChange(e) {
    setForm((previous) => ({
      ...previous,
      [e.target.name]: e.target.value,
    }));
  }

  async function handleSubmit(e) {
    e.preventDefault();

    if (loading) return;

    setLoading(true);
    setError("");

    try {
      const response = await inviteExternalResearcher(
        eventId,
        form
      );

      onSuccess?.(response);
      onClose();
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="external-overlay">
      <div className="external-modal">

        <div className="external-header">
          <div className="external-icon">
            <Globe size={26} />
          </div>

          <div>
            <h2>Inviter un expert externe</h2>
            <p>Élargissez votre réseau scientifique</p>
          </div>

          <button
            type="button"
            className="external-close"
            onClick={onClose}
            disabled={loading}
          >
            <X size={22} />
          </button>
        </div>

        {error && (
          <div className="external-error">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit}>

          <div className="external-grid">

            <label>
              Prénom *
              <input
                name="first_name"
                value={form.first_name}
                onChange={handleChange}
                placeholder="Prénom du chercheur"
                required
              />
            </label>

            <label>
              Nom *
              <input
                name="last_name"
                value={form.last_name}
                onChange={handleChange}
                placeholder="Nom du chercheur"
                required
              />
            </label>

          </div>

          <label>
            Adresse e-mail professionnelle *
            <input
              type="email"
              name="email"
              value={form.email}
              onChange={handleChange}
              placeholder="chercheur@universite.example"
              required
            />
          </label>

          <label>
            Institution *
            <input
              name="institution_name"
              value={form.institution_name}
              onChange={handleChange}
              placeholder="Université ou centre de recherche"
              required
            />
          </label>

          <div className="external-grid">

            <label>
              Pays *
              <input
                name="country"
                value={form.country}
                onChange={handleChange}
                placeholder="Ex : Tunisie"
                required
              />
            </label>

            <label>
              Rôle scientifique *
              <select
                name="role"
                value={form.role}
                onChange={handleChange}
              >
                <option value="REVIEWER">
                  Évaluateur
                </option>
                <option value="PRESIDENT">
                  Président
                </option>
              </select>
            </label>

          </div>

          <label>
            Domaine d'expertise
            <textarea
              name="expertise"
              value={form.expertise}
              onChange={handleChange}
              placeholder="IA, cybersécurité, réseaux..."
              rows={3}
            />
          </label>

          <div className="external-info">
            <Mail size={22} />

            <div>
              <strong>Invitation sécurisée</strong>
              <p>
                Un lien personnel valable pendant 7 jours
                permettra au nouvel expert d'activer son
                compte et de rejoindre le comité.
              </p>
            </div>
          </div>

          <div className="external-actions">

            <button
              type="button"
              className="external-cancel"
              onClick={onClose}
              disabled={loading}
            >
              Annuler
            </button>

            <button
              type="submit"
              className="external-submit"
              disabled={loading}
            >
              <Send size={17} />

              {loading
                ? "Envoi en cours..."
                : "Envoyer l'invitation"}
            </button>

          </div>
        </form>
      </div>
    </div>
  );
}
