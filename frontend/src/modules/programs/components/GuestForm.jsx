import { useState } from 'react'
import {
  formatProgramError,
  formatDateTime,
} from '../api/programApi'

export default function GuestForm({
  sessions,
  initialSession = null,
  onSave,
  onCancel,
}) {
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    affiliation: '',
    talk_title: '',
    biography: '',
    session: initialSession?.id || '',
    is_remote: initialSession?.mode === 'ONLINE',
  })

  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const selectedSession = sessions.find(
    item => String(item.id) === String(form.session)
  )

  function change(event) {
    const { name, value, checked, type } = event.target

    setForm(previous => ({
      ...previous,
      [name]: type === 'checkbox' ? checked : value,
    }))
  }

  function changeSession(event) {
    const value = event.target.value

    const session = sessions.find(
      item => String(item.id) === value
    )

    setForm(previous => ({
      ...previous,
      session: value,
      is_remote:
        session?.mode === 'ONLINE'
          ? true
          : session?.mode === 'ONSITE'
            ? false
            : previous.is_remote,
    }))
  }

  async function submit(event) {
    event.preventDefault()

    if (saving) return

    setError('')
    setSaving(true)

    try {
      await onSave({
        full_name: form.full_name.trim(),
        email: form.email.trim().toLowerCase(),
        affiliation: form.affiliation.trim(),
        talk_title: form.talk_title.trim(),
        biography: form.biography.trim(),
        session: form.session ? Number(form.session) : null,
        is_remote: form.is_remote,
      })
    } catch (err) {
      setError(formatProgramError(err))
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="pg-panel">

      <div className="pg-panel-heading">
        <div>
          <span className="pg-eyebrow">INVITES SCIENTIFIQUES</span>
          <h2>Ajouter un intervenant invite</h2>
          <p>
            Enregistrez un expert externe dans le programme scientifique.
          </p>
        </div>
      </div>

      <div className="pg-guest-banner">
        <div>
          <strong>Inscription gratuite automatique</strong>
          <p>
            Une inscription sera creee sans transaction bancaire.
          </p>
        </div>
        <strong className="pg-free-price">0 DA</strong>
      </div>

      {error && (
        <div className="pg-alert pg-alert-error" role="alert">
          {error}
        </div>
      )}

      <form className="pg-form" onSubmit={submit}>
        <fieldset disabled={saving}>
          <div className="pg-form-grid">

            <label className="pg-field">
              <span>Nom complet *</span>
              <input
                name="full_name"
                value={form.full_name}
                onChange={change}
                placeholder="Pr. Nom Prenom"
                maxLength={255}
                required
              />
            </label>

            <label className="pg-field">
              <span>Adresse e-mail *</span>
              <input
                type="email"
                name="email"
                value={form.email}
                onChange={change}
                placeholder="professeur@universite.edu"
                maxLength={254}
                required
              />
            </label>

            <label className="pg-field pg-full">
              <span>Affiliation scientifique *</span>
              <input
                name="affiliation"
                value={form.affiliation}
                onChange={change}
                placeholder="Universite, laboratoire ou organisme"
                maxLength={255}
                required
              />
            </label>

            <label className="pg-field pg-full">
              <span>Titre de la conference *</span>
              <input
                name="talk_title"
                value={form.talk_title}
                onChange={change}
                maxLength={500}
                required
              />
            </label>

            <label className="pg-field pg-full">
              <span>Session scientifique</span>

              <select
                name="session"
                value={form.session}
                onChange={changeSession}
              >
                <option value="">Affectation ulterieure</option>

                {sessions.map(session => (
                  <option key={session.id} value={session.id}>
                    {session.title} - {formatDateTime(session.start_at)}
                  </option>
                ))}
              </select>
            </label>

            <label className="pg-checkbox pg-full">
              <input
                type="checkbox"
                name="is_remote"
                checked={form.is_remote}
                onChange={change}
                disabled={
                  selectedSession?.mode === 'ONSITE' ||
                  selectedSession?.mode === 'ONLINE'
                }
              />

              <span>Intervention a distance</span>
            </label>

            <label className="pg-field pg-full">
              <span>Biographie scientifique</span>
              <textarea
                name="biography"
                value={form.biography}
                onChange={change}
                rows={4}
                placeholder="Expertise, parcours et domaines de recherche..."
              />
            </label>

          </div>

          <div className="pg-form-actions">
            <button
              type="button"
              className="pg-btn pg-btn-secondary"
              onClick={onCancel}
            >
              Annuler
            </button>

            <button
              type="submit"
              className="pg-btn pg-btn-primary"
              disabled={saving}
            >
              {saving ? 'Enregistrement...' : 'Ajouter l invite'}
            </button>
          </div>
        </fieldset>
      </form>
    </section>
  )
}
