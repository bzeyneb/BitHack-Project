
import { useState } from "react";

import {
  GraduationCap,
  User,
  LockKeyhole,
  Eye,
  EyeOff,
  ShieldCheck,
  ArrowRight,
} from "lucide-react";

import { Link } from "react-router-dom";
import { loginUser } from "./api";
import "./M1.css";

function Login({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();

    if (loading) return;

    setError("");
    setLoading(true);

    try {
      const response = await loginUser(
        username.trim(),
        password
      );

      onLogin(response.user);

    } catch (err) {
      setError(err.message);

    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="m1-login-page">

      <div className="m1-login-presentation">

        <div className="m1-login-logo">
          <GraduationCap size={40} />
        </div>

        <span>PLATEFORME UNIVERSITAIRE</span>

        <h1>
          La science commence
          par une rencontre.
        </h1>

        <p>
          Organisez, validez et valorisez
          vos manifestations scientifiques
          dans un espace numérique sécurisé.
        </p>

        <div className="m1-login-features">
          <p>
            <ShieldCheck size={20} />
            Gestion sécurisée des accès
          </p>

          <p>
            <ShieldCheck size={20} />
            Workflow de validation numérique
          </p>

          <p>
            <ShieldCheck size={20} />
            Suivi des manifestations scientifiques
          </p>
        </div>

        <small>BitHack 2.0 — Scientific Events</small>

      </div>

      <div className="m1-login-right">

        <form
          className="m1-login-form"
          onSubmit={handleSubmit}
        >

          <div className="m1-login-form-icon">
            <LockKeyhole size={28} />
          </div>

          <h2>Bienvenue</h2>

          <p>Connectez-vous à votre espace professionnel.</p>

          <label htmlFor="login-username">
            Identifiant
          </label>

          <div className="m1-login-input">
            <User size={20} />

            <input
              id="login-username"
              type="text"
              placeholder="Votre identifiant"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
            />
          </div>

          <label htmlFor="login-password">
            Mot de passe
          </label>

          <div className="m1-login-input">
            <LockKeyhole size={20} />

            <input
              id="login-password"
              type={showPassword ? "text" : "password"}
              placeholder="Votre mot de passe"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />

            <button
              type="button"
              aria-label={showPassword
                ? "Masquer le mot de passe"
                : "Afficher le mot de passe"}
              onClick={() => setShowPassword(!showPassword)}
            >
              {showPassword
                ? <EyeOff size={19} />
                : <Eye size={19} />}
            </button>
          </div>

          {error && (
            <div className="m1-login-error">
              {error}
            </div>
          )}

          <button
            type="submit"
            className="m1-login-submit"
            disabled={loading}
          >
            {loading ? "Connexion..." : "Se connecter"}
            <ArrowRight size={20} />
          </button>

          <div className="m1-login-security">
            <ShieldCheck size={17} />
            Authentification sécurisée
          </div>

          <p style={{ marginTop: 24, textAlign: "center", lineHeight: 1.9 }}>
            Auteur ou participant externe ?{" "}
            <Link to="/creer-compte" style={{ color: "#2563eb", fontWeight: 600, textDecoration: "none" }}>Créer un compte</Link>
            <br />
            <Link to="/" style={{ color: "#2563eb", textDecoration: "none" }}>Retour au portail public</Link>
          </p>

        </form>

      </div>

    </div>
  );
}

export default Login;
