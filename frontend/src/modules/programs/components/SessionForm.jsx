import { useState } from 'react'
import {
  SESSION_TYPES,
  SESSION_MODES,
  toLocalInput,
  toApiDate,
  formatProgramError,
} from '../api/programApi'

export default function SessionForm({
  event,
  session = null,
  onSave,
  onCancel,
}) {
  const editing = Boolean(session)

  const [form, setForm] = useState({
    title: session?.title || '',
    theme: session?.theme || '',
    session_type: session?.session_type || 'ORAL',
    mode: session?.mode || 'ONSITE',
    start_at: toLocalInput(
      session?.start_at || event?.start_date
    ),
    end_at: toLocalInput(
      session?.end_at ||
      (event?.start_date
        ? new Date(
            new Date(event.start_date).getTime() + 3600000
          ).toISOString()
        : '')
    ),
    room: session?.room || '',
    meeting_url: session?.meeting_url || '',
    chair_name: session?.chair_name || '',
    description: session?.description || '',
    reason: '',
  })

  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  function change(event) {
    const { name, value } = event.target

    setForm(previous => ({
      ...previous,
      [name]: value,
    }))
  }

  async function submit(eventSubmit) {
    eventSubmit.preventDefault()

    if (saving) return

    setError('')

    const start = new Date(form.start_at)
    const end = new Date(form.end_at)

    if (end <= start) {
      setError('La fin doit etre posterieure au debut.')
      return
    }

    if (
      start < new Date(event.start_date) ||
      end > new Date(event.end_date)
    ) {
      setError('La session doit respecter les dates de la manifestation.')
      return
    }

    if (form.mode !== 'ONLINE' && !form.room.trim()) {
      setError('Veuillez indiquer une salle.')
      return
    }

    if (
      form.mode !== 'ONSITE' &&
      !form.meeting_url.trim()
    ) {
      setError('Le lien de visioconference est obligatoire.')
      return
    }

    if (editing && !form.reason.trim()) {
      setError('Le motif de modification est obligatoire.')
      return
    }

    const payload = {
      title: form.title.trim(),
      theme: form.theme ? Number(form.theme) : null,
      session_type: form.session_type,
      mode: form.mode,
      start_at: toApiDate(form.start_at),
      end_at: toApiDate(form.end_at),
      room: form.mode === 'ONLINE'
        ? ''
        : form.room.trim(),
      meeting_url: form.mode === 'ONSITE'
        ? ''
        : form.meeting_url.trim(),
      chair_name: form.chair_name.trim(),
      description: form.description.trim(),
    }

    if (editing) {
      payload.reason = form.reason.trim()
    }

    setSaving(true)

    try {
      await onSave(payload)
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
          <span className="pg-eyebrow">
            PROGRAMMATION SCIENTIFIQUE
          </span>

          <h2>
            {editing
              ? 'Modifier la session'
              : 'Nouvelle session'}
          </h2>

          <p>
            Configurez le contenu, les horaires et
            les ressources de votre session.
          </p>
        </div>
      </div>

      {error && (
        <div className="pg-alert pg-alert-error" role="alert">
          {error}
        </div>
      )}

      <form className="pg-form" onSubmit={submit}>
        <fieldset disabled={saving}>
          <div className="pg-form-grid">

            <label className="pg-field pg-full">
              <span>Titre de la session *</span>
              <input
                name="title"
                value={form.title}
                onChange={change}
                placeholder="Ex : Intelligence artificielle appliquee"
                maxLength={255}
                required
              />
            </label>

            <label className="pg-field">
              <span>Type de session *</span>
              <select
                name="session_type"
                value={form.session_type}
                onChange={change}
              >
                {Object.entries(SESSION_TYPES).map(
                  ([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  )
                )}
              </select>
            </label>

            <label className="pg-field">
              <span>Theme scientifique</span>
              <select
                name="theme"
                value={form.theme}
                onChange={change}
              >
                <option value="">Tous les themes</option>

                {(event?.themes || []).map(theme => (
                  <option key={theme.id} value={theme.id}>
                    {theme.name}
                  </option>
                ))}
              </select>
            </label>

            <label className="pg-field pg-full">
              <span>Mode de participation *</span>

              <div className="pg-mode-options">
                {Object.entries(SESSION_MODES).map(
                  ([value, label]) => (
                    <button
                      key={value}
                      type="button"
                      aria-pressed={form.mode === value}
                      className={
                        `pg-mode-option ${
                          form.mode === value
                            ? 'is-selected'
                            : ''
                        }`
                      }
                      onClick={() => setForm(previous => ({
                        ...previous,
                        mode: value,
                      }))}
                    >
                      {label}
                    </button>
                  )
                )}
              </div>
            </label>

            <label className="pg-field">
              <span>Date et heure de debut *</span>
              <input
                type="datetime-local"
                name="start_at"
                value={form.start_at}
                onChange={change}
                min={toLocalInput(event?.start_date)}
                max={toLocalInput(event?.end_date)}
                required
              />
            </label>

            <label className="pg-field">
              <span>Date et heure de fin *</span>
              <input
                type="datetime-local"
                name="end_at"
                value={form.end_at}
                onChange={change}
                min={form.start_at}
                max={toLocalInput(event?.end_date)}
                required
              />
            </label>

            {form.mode !== 'ONLINE' && (
              <label className="pg-field">
                <span>Salle *</span>
                <input
                  name="room"
                  value={form.room}
                  onChange={change}
                  placeholder="Ex : Amphi A"
                  maxLength={255}
                  required
                />
              </label>
            )}

            {form.mode !== 'ONSITE' && (
              <label className="pg-field">
                <span>Lien de visioconference *</span>
                <input
                  type="url"
                  name="meeting_url"
                  value={form.meeting_url}
                  onChange={change}
                  placeholder="https://meet.example.com/..."
                  maxLength={1000}
                  required
                />
                <small>
                  Ce lien reste prive dans le programme public.
                </small>
              </label>
            )}

            <label className="pg-field pg-full">
              <span>President de session</span>
              <input
                name="chair_name"
                value={form.chair_name}
                onChange={change}
                maxLength={255}
                placeholder="Nom du responsable scientifique"
              />
            </label>

            <label className="pg-field pg-full">
              <span>Description</span>
              <textarea
                name="description"
                value={form.description}
                onChange={change}
                rows={3}
                placeholder="Objectifs et contenu de la session..."
              />
            </label>

            {editing && (
              <label className="pg-field pg-full">
                <span>Motif de modification *</span>
                <textarea
                  name="reason"
                  value={form.reason}
                  onChange={change}
                  rows={2}
                  maxLength={2000}
                  required
                />
              </label>
            )}

          </div>

          <div className="pg-info">
            Le serveur controle automatiquement les conflits
            de salles, les horaires et les ressources.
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
            >
              {saving
                ? 'Enregistrement...'
                : editing
                  ? 'Enregistrer les modifications'
                  : 'Creer la session'}
            </button>
          </div>
        </fieldset>
      </form>
    </section>
  )
}
