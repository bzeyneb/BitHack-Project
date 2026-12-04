import { useState } from 'react'
import {
  formatProgramError,
  SESSION_TYPES,
} from '../api/programApi'

export default function CommunicationForm({
  session,
  submissions,
  onSave,
  onCancel,
}) {
  const eligible = submissions.filter(item =>
    item.accepted_format === session.session_type &&
    (!session.theme || Number(item.theme) === Number(session.theme))
  )

  const remaining = Math.max(
    0,
    session.duration_minutes - session.used_minutes
  )

  const nextPosition = Math.max(
    0,
    ...(session.communications || []).map(item => item.position)
  ) + 1

  const [submissionId, setSubmissionId] = useState('')
  const [presenterId, setPresenterId] = useState('')
  const [duration, setDuration] = useState(Math.min(15, remaining))
  const [position, setPosition] = useState(nextPosition)

  const [mode, setMode] = useState(
    session.mode === 'ONLINE' ? 'REMOTE' : 'ONSITE'
  )

  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  const selected = eligible.find(
    item => String(item.id) === String(submissionId)
  )

  async function submit(event) {
    event.preventDefault()

    if (saving) return

    setError('')

    if (!selected || !presenterId) {
      setError('Selectionnez une communication et son presentateur.')
      return
    }

    if (Number(duration) < 1 || Number(duration) > remaining) {
      setError('La duree depasse le temps disponible.')
      return
    }

    setSaving(true)

    try {
      await onSave({
        submission_id: Number(submissionId),
        presenter_id: Number(presenterId),
        position: Number(position),
        duration_minutes: Number(duration),
        presentation_mode: mode,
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
          <span className="pg-eyebrow">COMMUNICATIONS</span>
          <h2>Affecter une communication</h2>
          <p>{session.title}</p>
        </div>
      </div>

      <div className="pg-info">
        {SESSION_TYPES[session.session_type]} - {remaining} min disponibles
      </div>

      {error && (
        <div className="pg-alert pg-alert-error" role="alert">
          {error}
        </div>
      )}

      {eligible.length === 0 && (
        <div className="pg-empty">
          Aucune communication acceptee compatible et non affectee.
        </div>
      )}

      <form className="pg-form" onSubmit={submit}>
        <fieldset disabled={saving}>
          <div className="pg-form-grid">

            <label className="pg-field pg-full">
              <span>Communication acceptee *</span>

              <select
                value={submissionId}
                onChange={event => {
                  setSubmissionId(event.target.value)
                  setPresenterId('')
                }}
                required
              >
                <option value="">Choisir une communication</option>

                {eligible.map(item => (
                  <option key={item.id} value={item.id}>
                    {item.title}
                  </option>
                ))}
              </select>
            </label>

            <label className="pg-field pg-full">
              <span>Presentateur *</span>

              <select
                value={presenterId}
                onChange={event => setPresenterId(event.target.value)}
                disabled={!selected}
                required
              >
                <option value="">Choisir un auteur</option>

                {(selected?.authors || []).map(author => (
                  <option key={author.id} value={author.id}>
                    {author.full_name}
                    {author.author_order === 1 ? ' - Auteur principal' : ''}
                  </option>
                ))}
              </select>
            </label>

            <label className="pg-field">
              <span>Duree en minutes *</span>
              <input
                type="number"
                min="1"
                max={Math.min(remaining, 480)}
                value={duration}
                onChange={event => setDuration(event.target.value)}
                required
              />
            </label>

            <label className="pg-field">
              <span>Ordre de passage *</span>
              <input
                type="number"
                min="1"
                value={position}
                onChange={event => setPosition(event.target.value)}
                required
              />
            </label>

            <label className="pg-field pg-full">
              <span>Mode de presentation *</span>

              <select
                value={mode}
                onChange={event => setMode(event.target.value)}
              >
                {session.mode !== 'ONLINE' && (
                  <option value="ONSITE">Presentiel</option>
                )}

                {session.mode !== 'ONSITE' && (
                  <option value="REMOTE">A distance</option>
                )}
              </select>
            </label>

          </div>

          <div className="pg-info">
            Les conflits horaires du presentateur sont verifies
            automatiquement par le serveur.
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
              disabled={
                saving ||
                eligible.length === 0 ||
                remaining === 0
              }
            >
              {saving ? 'Affectation...' : 'Ajouter au programme'}
            </button>
          </div>
        </fieldset>
      </form>
    </section>
  )
}
