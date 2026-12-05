import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'

import {
  CalendarDays,
  FileText,
  Users,
  Clock,
  Plus,
  Globe,
  RefreshCw,
  CheckCircle,
  Settings,
  Search,
} from 'lucide-react'

import {
  programApi,
  formatProgramError,
  formatDateTime,
  toLocalInput,
  toApiDate,
  SESSION_TYPES,
  SESSION_MODES,
} from '../api/programApi'

import SessionForm from '../components/SessionForm'
import CommunicationForm from '../components/CommunicationForm'
import GuestForm from '../components/GuestForm'
import SessionCard from '../components/SessionCard'

import '../programs.css'

function StatCard({ icon, label, value, description }) {
  return (
    <article className="pg-stat">
      <div className="pg-stat-icon">{icon}</div>
      <span>{label}</span>
      <strong>{value}</strong>
      <small>{description}</small>
    </article>
  )
}

function localDay(value) {
  return toLocalInput(value).slice(0, 10)
}

function dayLabel(value) {
  return new Intl.DateTimeFormat('fr-FR', {
    dateStyle: 'full',
  }).format(new Date(`${value}T12:00:00`))
}

function DeadlineForm({ settings, event, onSave, onCancel }) {
  const [deadline, setDeadline] = useState(
    toLocalInput(settings?.author_registration_deadline)
  )

  const [reason, setReason] = useState('')
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function submit(e) {
    e.preventDefault()

    if (saving) return

    setError('')
    setSaving(true)

    try {
      await onSave({
        author_registration_deadline: toApiDate(deadline),
        reason: reason.trim(),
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
          <span className="pg-eyebrow">REGLE RG08</span>
          <h2>Date limite des inscriptions auteurs</h2>
          <p>
            Par defaut : 15 jours avant la manifestation.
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
              <span>Nouvelle date limite *</span>
              <input
                type="datetime-local"
                value={deadline}
                onChange={e => setDeadline(e.target.value)}
                min={toLocalInput(new Date())}
                max={toLocalInput(event.start_date)}
                required
              />
            </label>

            <label className="pg-field pg-full">
              <span>Motif de modification *</span>
              <textarea
                value={reason}
                onChange={e => setReason(e.target.value)}
                rows={3}
                maxLength={2000}
                required
              />
            </label>

          </div>

          <div className="pg-info">
            Le moteur de traitement prevoit un rappel 7 jours
            avant la date limite et le retrait des communications
            sans auteur inscrit et en regle.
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
              {saving ? 'Enregistrement...' : 'Enregistrer'}
            </button>
          </div>
        </fieldset>
      </form>
    </section>
  )
}

function EventWorkspace({ event }) {
  const [sessions, setSessions] = useState([])
  const [submissions, setSubmissions] = useState([])
  const [guests, setGuests] = useState([])
  const [settings, setSettings] = useState(null)

  const [loading, setLoading] = useState(true)
  const [loadFailed, setLoadFailed] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [revision, setRevision] = useState(0)
  const [publishing, setPublishing] = useState(false)

  const [editor, setEditor] = useState(null)
  const [search, setSearch] = useState('')
  const [dayFilter, setDayFilter] = useState('')
  const [roomFilter, setRoomFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [modeFilter, setModeFilter] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    const signal = controller.signal

    Promise.all([
      programApi.listSessions(event.id, signal),
      programApi.listEligibleSubmissions(event.id, signal),
      programApi.listGuests(event.id, signal),
      programApi.getSettings(event.id, signal),
    ])
      .then(([sessionData, submissionData, guestData, settingsData]) => {
        if (signal.aborted) return

        setSessions(sessionData)
        setSubmissions(submissionData)
        setGuests(guestData)
        setSettings(settingsData)
        setLoadFailed(false)
        setLoading(false)
      })
      .catch(err => {
        if (signal.aborted) return

        setError(formatProgramError(err))
        setLoadFailed(true)
        setLoading(false)
      })

    return () => controller.abort()
  }, [event.id, revision])

  function reload() {
    setLoading(true)
    setLoadFailed(false)
    setError('')
    setRevision(previous => previous + 1)
  }

  function openEditor(type, session = null) {
    setSuccess('')
    setError('')
    setEditor({ type, session })
  }

  function closeEditor() {
    setEditor(null)
  }

  async function saveSession(data) {
    if (editor.session) {
      await programApi.updateSession(editor.session.id, data)
      setSuccess('Session modifiee avec succes.')
    } else {
      await programApi.createSession(event.id, data)
      setSuccess('Session creee avec succes.')
    }

    closeEditor()
    reload()
  }

  async function saveCommunication(data) {
    await programApi.addCommunication(editor.session.id, data)

    closeEditor()
    setSuccess('Communication ajoutee au programme.')
    reload()
  }

  async function saveGuest(data) {
    await programApi.createGuest(event.id, data)

    closeEditor()
    setSuccess('Invite ajoute avec inscription gratuite.')
    reload()
  }

  async function saveDeadline(data) {
    await programApi.updateSettings(event.id, data)

    closeEditor()
    setSuccess('Date limite mise a jour.')
    reload()
  }

  async function publish() {
    if (publishing || sessions.length === 0) return

    const confirmed = window.confirm(
      'Confirmer la publication du programme scientifique ?'
    )

    if (!confirmed) return

    setPublishing(true)
    setError('')
    setSuccess('')

    try {
      await programApi.publishProgram(event.id)
      setSuccess('Programme scientifique publie avec succes.')
      reload()
    } catch (err) {
      setError(formatProgramError(err))
    } finally {
      setPublishing(false)
    }
  }

  const totalCommunications = sessions.reduce(
    (total, session) =>
      total + (session.communications || []).length,
    0
  )

  const totalMinutes = sessions.reduce(
    (total, session) =>
      total + Number(session.duration_minutes || 0),
    0
  )

  const days = [...new Set(
    sessions.map(session => localDay(session.start_at))
  )].sort()

  const rooms = [...new Set(
    sessions.map(session => session.room).filter(Boolean)
  )].sort()

  const filtered = sessions.filter(session => {
    const text = [
      session.title,
      session.theme_name,
      session.room,
      session.chair_name,
      ...(session.communications || []).map(item => item.title),
    ].filter(Boolean).join(' ').toLowerCase()

    return (
      (!search || text.includes(search.trim().toLowerCase())) &&
      (!dayFilter || localDay(session.start_at) === dayFilter) &&
      (!roomFilter || session.room === roomFilter) &&
      (!typeFilter || session.session_type === typeFilter) &&
      (!modeFilter || session.mode === modeFilter)
    )
  }).sort(
    (a, b) => new Date(a.start_at) - new Date(b.start_at)
  )

  const grouped = filtered.reduce((result, session) => {
    const day = localDay(session.start_at)

    if (!result[day]) result[day] = []

    result[day].push(session)

    return result
  }, {})

  if (loading) {
    return (
      <div className="pg-empty" role="status">
        Chargement du programme scientifique...
      </div>
    )
  }

  if (loadFailed) {
    return (
      <section className="pg-panel">
        <div className="pg-alert pg-alert-error" role="alert">
          {error}
        </div>

        <button
          type="button"
          className="pg-btn pg-btn-secondary"
          onClick={reload}
        >
          <RefreshCw size={16} /> Reessayer
        </button>
      </section>
    )
  }

  return (
    <>

      {error && (
        <div className="pg-alert pg-alert-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="pg-alert pg-alert-success" role="status">
          <CheckCircle size={18} />
          {success}
        </div>
      )}

      <section className="pg-event-banner">
        <div>
          <span className="pg-eyebrow">MANIFESTATION SELECTIONNEE</span>
          <h2>{event.title}</h2>
          <p>
            {formatDateTime(event.start_date)}
            {' - '}
            {formatDateTime(event.end_date)}
          </p>
          {event.location && <p>{event.location}</p>}
        </div>

        <span className={
          `pg-tag ${settings?.is_published
            ? 'pg-tag-green'
            : 'pg-tag-orange'}`
        }>
          {settings?.is_published ? 'Programme publie' : 'Brouillon'}
        </span>
      </section>

      <div className="pg-stats">
        <StatCard
          icon={<CalendarDays size={22} />}
          label="Sessions"
          value={sessions.length}
          description="Sessions programmees"
        />

        <StatCard
          icon={<FileText size={22} />}
          label="Communications"
          value={totalCommunications}
          description={`${submissions.length} restant a affecter`}
        />

        <StatCard
          icon={<Users size={22} />}
          label="Invites scientifiques"
          value={guests.length}
          description="Inscription gratuite"
        />

        <StatCard
          icon={<Clock size={22} />}
          label="Duree cumulee"
          value={`${Math.floor(totalMinutes / 60)}h ${totalMinutes % 60}m`}
          description="Toutes sessions confondues"
        />
      </div>

      <section className="pg-panel">
        <div className="pg-panel-heading">
          <div>
            <span className="pg-eyebrow">CONTROLE DES INSCRIPTIONS</span>
            <h3>Maintien des communications</h3>
            <p>
              Au moins un auteur inscrit et en regle avant la date limite.
            </p>
          </div>

          <button
            type="button"
            className="pg-btn pg-btn-secondary"
            disabled={Boolean(editor)}
            onClick={() => openEditor('deadline')}
          >
            <Settings size={16} />
            Configurer
          </button>
        </div>

        <div className="pg-deadline">
          <Clock size={22} />

          <div>
            <small>Date limite des auteurs</small>
            <strong>
              {formatDateTime(settings?.author_registration_deadline)}
            </strong>
          </div>

          <span className="pg-tag pg-tag-blue">RG08</span>
        </div>
      </section>

      <div className="pg-toolbar">
        <button
          type="button"
          className="pg-btn pg-btn-primary"
          disabled={Boolean(editor)}
          onClick={() => openEditor('session')}
        >
          <Plus size={18} />
          Nouvelle session
        </button>

        <button
          type="button"
          className="pg-btn pg-btn-secondary"
          disabled={Boolean(editor)}
          onClick={() => openEditor('guest')}
        >
          <Users size={18} />
          Ajouter un invite
        </button>

        {settings?.is_published ? (
          <Link
            className="pg-btn pg-btn-secondary"
            to={`/programme/${event.slug}`}
          >
            <Globe size={18} />
            Voir le programme public
          </Link>
        ) : (
          <button
            type="button"
            className="pg-btn pg-btn-green"
            onClick={publish}
            disabled={
              publishing ||
              sessions.length === 0 ||
              Boolean(editor)
            }
          >
            <Globe size={18} />
            {publishing ? 'Publication...' : 'Publier le programme'}
          </button>
        )}

        <button
          type="button"
          className="pg-btn pg-btn-secondary"
          disabled={Boolean(editor) || publishing}
          onClick={reload}
          aria-label="Actualiser le programme"
        >
          <RefreshCw size={17} />
        </button>
      </div>

      {editor && (
        <div className="pg-editor">

          {editor.type === 'session' && (
            <SessionForm
              key={editor.session?.id || 'new'}
              event={event}
              session={editor.session}
              onSave={saveSession}
              onCancel={closeEditor}
            />
          )}

          {editor.type === 'communication' && (
            <CommunicationForm
              key={editor.session.id}
              session={editor.session}
              submissions={submissions}
              onSave={saveCommunication}
              onCancel={closeEditor}
            />
          )}

          {editor.type === 'guest' && (
            <GuestForm
              sessions={sessions}
              initialSession={editor.session}
              onSave={saveGuest}
              onCancel={closeEditor}
            />
          )}

          {editor.type === 'deadline' && (
            <DeadlineForm
              event={event}
              settings={settings}
              onSave={saveDeadline}
              onCancel={closeEditor}
            />
          )}

        </div>
      )}

      {!editor && (
        <>
          <section className="pg-panel">
            <div className="pg-panel-heading">
              <div>
                <span className="pg-eyebrow">AGENDA SCIENTIFIQUE</span>
                <h2>Planning des sessions</h2>
                <p>
                  {filtered.length} session(s) affichee(s)
                </p>
              </div>
            </div>

            <div className="pg-filters">
              <label className="pg-search">
                <Search size={18} />
                <input
                  aria-label="Rechercher une session"
                  placeholder="Rechercher..."
                  value={search}
                  onChange={e => setSearch(e.target.value)}
                />
              </label>

              <select
                aria-label="Filtrer par jour"
                value={dayFilter}
                onChange={e => setDayFilter(e.target.value)}
              >
                <option value="">Tous les jours</option>
                {days.map(day => (
                  <option key={day} value={day}>
                    {dayLabel(day)}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filtrer par salle"
                value={roomFilter}
                onChange={e => setRoomFilter(e.target.value)}
              >
                <option value="">Toutes les salles</option>
                {rooms.map(room => (
                  <option key={room} value={room}>{room}</option>
                ))}
              </select>

              <select
                aria-label="Filtrer par type"
                value={typeFilter}
                onChange={e => setTypeFilter(e.target.value)}
              >
                <option value="">Tous les types</option>
                {Object.entries(SESSION_TYPES).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>

              <select
                aria-label="Filtrer par mode"
                value={modeFilter}
                onChange={e => setModeFilter(e.target.value)}
              >
                <option value="">Tous les modes</option>
                {Object.entries(SESSION_MODES).map(([value, label]) => (
                  <option key={value} value={value}>{label}</option>
                ))}
              </select>

              <button
                type="button"
                className="pg-btn pg-btn-secondary"
                onClick={() => {
                  setSearch('')
                  setDayFilter('')
                  setRoomFilter('')
                  setTypeFilter('')
                  setModeFilter('')
                }}
              >
                Reinitialiser
              </button>
            </div>
          </section>

          {filtered.length === 0 && (
            <div className="pg-empty">
              <CalendarDays size={36} />
              <h3>Aucune session a afficher</h3>
              <p>
                {sessions.length
                  ? 'Modifiez les filtres de recherche.'
                  : 'Creez votre premiere session scientifique.'}
              </p>
            </div>
          )}

          {Object.entries(grouped).map(([day, items]) => (
            <section className="pg-day-group" key={day}>
              <div className="pg-day-heading">
                <CalendarDays size={20} />
                <h3>{dayLabel(day)}</h3>
                <span className="pg-tag">{items.length} session(s)</span>
              </div>

              <div className="pg-session-grid">
                {items.map(session => (
                  <SessionCard
                    key={session.id}
                    session={session}
                    onEdit={item => openEditor('session', item)}
                    onAddCommunication={item =>
                      openEditor('communication', item)
                    }
                    onAddGuest={item => openEditor('guest', item)}
                  />
                ))}
              </div>
            </section>
          ))}

          <section className="pg-panel">
            <div className="pg-panel-heading">
              <div>
                <span className="pg-eyebrow">INTERVENANTS</span>
                <h2>Invites scientifiques ({guests.length})</h2>
              </div>
            </div>

            {guests.length === 0 && (
              <p className="pg-muted">
                Aucun invite scientifique enregistre.
              </p>
            )}

            <div className="pg-guest-grid">
              {guests.map(guest => (
                <article className="pg-guest-card" key={guest.id}>
                  <div className="pg-guest-avatar">
                    {guest.full_name.slice(0, 2).toUpperCase()}
                  </div>

                  <h3>{guest.full_name}</h3>
                  <p>{guest.affiliation}</p>
                  <strong>{guest.talk_title}</strong>

                  <p>
                    {guest.session_title || 'Session non affectee'}
                  </p>

                  <div className="pg-tags">
                    <span className="pg-tag pg-tag-green">
                      {Number(guest.registration_amount) === 0
                        ? 'Gratuit - 0 DA'
                        : `${guest.registration_amount} DA`}
                    </span>

                    <span className="pg-tag">
                      {guest.is_remote ? 'Distance' : 'Presentiel'}
                    </span>
                  </div>
                </article>
              ))}
            </div>
          </section>
        </>
      )}
    </>
  )
}

export default function ProgramDashboard() {
  const [events, setEvents] = useState([])
  const [eventId, setEventId] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()

    programApi.listEvents(controller.signal)
      .then(data => {
        if (controller.signal.aborted) return

        setEvents(data)
        setEventId(data.length ? String(data[0].id) : '')
        setLoading(false)
      })
      .catch(err => {
        if (controller.signal.aborted) return

        setError(formatProgramError(err))
        setLoading(false)
      })

    return () => controller.abort()
  }, [])

  const selected = events.find(
    event => String(event.id) === eventId
  )

  return (
    <main className="pg-page">
      <header className="pg-hero">
        <div>
          <span className="pg-eyebrow">
            CHINGUETT / ORGANISATION SCIENTIFIQUE
          </span>

          <h1>Planning scientifique</h1>

          <p>
            Organisez les sessions, affectez les communications,
            gerez les invites et publiez votre programme.
          </p>
        </div>

        <CalendarDays size={64} aria-hidden="true" />
      </header>

      <div className="pg-toolbar">
        <Link
          className="pg-btn pg-btn-secondary"
          to="/organisateur"
        >
          Retour espace organisateur
        </Link>
      </div>

      {error && (
        <div className="pg-alert pg-alert-error" role="alert">
          {error}
        </div>
      )}

      {loading ? (
        <div className="pg-empty" role="status">
          Chargement des manifestations...
        </div>
      ) : events.length === 0 ? (
        !error && (
          <div className="pg-empty">
            <CalendarDays size={40} />
            <h3>Aucune manifestation disponible</h3>
            <p>
              Seules les manifestations publiees et autorisees
              peuvent etre programmees.
            </p>

            <Link to="/organisateur" className="pg-btn pg-btn-primary">
              Mes manifestations
            </Link>
          </div>
        )
      ) : (
        <>
          <section className="pg-panel">
            <label className="pg-field">
              <span>Selectionner une manifestation</span>

              <select
                value={eventId}
                onChange={e => setEventId(e.target.value)}
              >
                {events.map(event => (
                  <option key={event.id} value={event.id}>
                    {event.title}
                  </option>
                ))}
              </select>
            </label>
          </section>

          {selected && (
            <EventWorkspace key={selected.id} event={selected} />
          )}
        </>
      )}
    </main>
  )
}
