import { useState } from 'react'
import { Link } from 'react-router-dom'
import { GraduationCap, UserPlus, ArrowRight } from 'lucide-react'
import { useAuth } from '../../auth/AuthContext'
import '../M1/M1.css'
import './accounts.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'

const fields = [
  ['first_name', 'Prénom', 'text', 'given-name'],
  ['last_name', 'Nom', 'text', 'family-name'],
  ['email', 'Adresse e-mail (votre identifiant)', 'email', 'email'],
  ['institution', 'Établissement', 'text', 'organization'],
  ['country', 'Pays', 'text', 'country-name'],
  ['password', 'Mot de passe (8 car. min.)', 'password', 'new-password'],
  ['confirm', 'Confirmation', 'password', 'new-password'],
]

async function createAccount(data) {
  await fetch(`${API}/m1/auth/csrf/`, { credentials: 'include' })
  const token = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)
  const response = await fetch(`${API}/accounts/register/`, {
    method: 'POST',
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      'X-CSRFToken': token ? decodeURIComponent(token[1]) : '',
    },
    body: JSON.stringify(data),
  })
  const body = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(body.error || `Erreur ${response.status}`)
  }
  return body.user
}

export default function CreateAccountPage() {
  const { user, handleLogin } = useAuth()
  const [form, setForm] = useState({})
  const [consent, setConsent] = useState(false)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function submit(event) {
    event.preventDefault()
    if (form.password !== form.confirm) {
      setError('Les mots de passe ne correspondent pas.')
      return
    }
    setSaving(true)
    setError('')
    try {
      handleLogin(await createAccount({ ...form, consent }))
    } catch (err) {
      setError(err.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="m1-login-page account-page">
      <div className="m1-login-presentation">
        <div className="m1-login-logo">
          <GraduationCap size={45} />
        </div>
        <span>ESPACE EXTERNE</span>
        <h1>Rejoignez la communauté scientifique.</h1>
        <p>
          Créez votre compte pour soumettre vos communications et suivre
          vos inscriptions.
        </p>
        <small>BitHack 2.0 — Scientific Events</small>
      </div>

      <div className="m1-login-right">
        {user ? (
          <div className="m1-login-form">
            <h2>Bienvenue {user.full_name}</h2>
            <p>Vous êtes connecté.</p>
            <div className="account-actions">
              <Link to="/communications" className="m1-login-submit">
                Voir les appels à communications <ArrowRight size={20} />
              </Link>
              <Link to="/inscription" className="account-secondary">
                M'inscrire à une manifestation
              </Link>
              <Link to="/" className="account-secondary">
                Aller à l'accueil
              </Link>
            </div>
          </div>
        ) : (
          <form className="m1-login-form" onSubmit={submit}>
            <div className="m1-login-form-icon">
              <UserPlus size={28} />
            </div>
            <h2>Créer un compte</h2>
            <p>Pour les auteurs et participants hors de l'université.</p>

            <div className="account-grid">
              {fields.map(([name, label, type, autoComplete]) => (
                <div key={name} className={name === 'email' ? 'account-wide' : undefined}>
                  <label htmlFor={`account-${name}`}>{label}</label>
                  <div className="m1-login-input">
                    <input
                      id={`account-${name}`}
                      type={type}
                      autoComplete={autoComplete}
                      required
                      maxLength={150}
                      value={form[name] || ''}
                      onChange={(e) => setForm({ ...form, [name]: e.target.value })}
                    />
                  </div>
                </div>
              ))}
            </div>

            <label className="account-consent">
              <input type="checkbox" required checked={consent} onChange={(e) => setConsent(e.target.checked)} />
              <span>
                J'accepte le traitement de mes données personnelles pour la
                gestion des manifestations scientifiques (loi 18-07).
              </span>
            </label>

            {error && <div role="alert" className="m1-login-error">{error}</div>}

            <button type="submit" className="m1-login-submit" disabled={saving}>
              {saving ? 'Création…' : 'Créer mon compte'}
              <ArrowRight size={20} />
            </button>

            <p className="account-links">
              Déjà inscrit ? <Link to="/login">Se connecter</Link>
              <br />
              <Link to="/">Retour au portail public</Link>
            </p>
          </form>
        )}
      </div>
    </div>
  )
}
