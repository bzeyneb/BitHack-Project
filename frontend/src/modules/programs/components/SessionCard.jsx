import {
  CalendarDays,
  Clock,
  MapPin,
  Video,
  Users,
  Pencil,
  Plus,
  Mic,
} from 'lucide-react'

import {
  SESSION_TYPES,
  SESSION_MODES,
  formatDateTime,
  formatTime,
} from '../api/programApi'

export default function SessionCard({
  session,
  onEdit,
  onAddCommunication,
  onAddGuest,
}) {
  const communications = session.communications || []
  const guests = session.guests || []

  const duration = Number(session.duration_minutes || 0)
  const used = Number(session.used_minutes || 0)
  const remaining = Math.max(0, duration - used)

  const percentage = duration
    ? Math.min(100, Math.round(used / duration * 100))
    : 0

  return (
    <article className={`pg-session-card pg-type-${session.session_type.toLowerCase()}`}>

      <div className="pg-session-top">
        <div className="pg-tags">
          <span className="pg-tag pg-tag-blue">
            {SESSION_TYPES[session.session_type]}
          </span>

          <span className="pg-tag">
            {SESSION_MODES[session.mode]}
          </span>

          {session.is_completed && (
            <span className="pg-tag pg-tag-green">
              Terminee
            </span>
          )}
        </div>

        <button
          type="button"
          className="pg-icon-button"
          title="Modifier la session"
          aria-label={`Modifier ${session.title}`}
          disabled={session.is_completed}
          onClick={() => onEdit(session)}
        >
          <Pencil size={17} />
        </button>
      </div>

      <h3>{session.title}</h3>

      {session.theme_name && (
        <p className="pg-theme">{session.theme_name}</p>
      )}

      <div className="pg-session-meta">
        <span>
          <CalendarDays size={16} />
          {formatDateTime(session.start_at)}
        </span>

        <span>
          <Clock size={16} />
          {formatTime(session.start_at)} - {formatTime(session.end_at)}
          {' '}({duration} min)
        </span>

        {session.room && (
          <span>
            <MapPin size={16} />
            {session.room}
          </span>
        )}

        {session.mode !== 'ONSITE' && (
          <span>
            <Video size={16} />
            Visioconference
          </span>
        )}

        {session.chair_name && (
          <span>
            <Users size={16} />
            President : {session.chair_name}
          </span>
        )}
      </div>

      {session.description && (
        <p className="pg-description">{session.description}</p>
      )}

      <div className="pg-capacity">
        <div className="pg-capacity-heading">
          <strong>Temps des communications</strong>
          <span>{used} / {duration} min</span>
        </div>

        <div
          className="pg-progress"
          role="progressbar"
          aria-label="Temps des communications"
          aria-valuenow={percentage}
          aria-valuemin={0}
          aria-valuemax={100}
        >
          <div style={{ width: `${percentage}%` }} />
        </div>

        <small>{remaining} min disponibles pour les communications</small>
      </div>

      <div className="pg-session-content">
        <h4>Communications ({communications.length})</h4>

        {communications.length === 0 && (
          <p className="pg-muted">
            Aucune communication affectee.
          </p>
        )}

        {communications.map(item => (
          <div className="pg-communication-row" key={item.id}>
            <span className="pg-position">{item.position}</span>

            <div className="pg-row-content">
              <strong>{item.title}</strong>
              <small>
                {item.presenter_name} - {item.duration_minutes} min
              </small>
            </div>

            <span className="pg-tag">
              {item.presentation_mode === 'REMOTE'
                ? 'Distance'
                : 'Presentiel'}
            </span>
          </div>
        ))}

        {guests.length > 0 && (
          <>
            <h4>Invites scientifiques ({guests.length})</h4>

            {guests.map(guest => (
              <div className="pg-guest-row" key={guest.id}>
                <Mic size={18} />

                <div className="pg-row-content">
                  <strong>{guest.full_name}</strong>
                  <small>{guest.affiliation}</small>
                  <small>{guest.talk_title}</small>
                </div>

                <span className="pg-tag pg-tag-green">
                  Invite
                </span>
              </div>
            ))}
          </>
        )}
      </div>

      <div className="pg-card-actions">
        <button
          type="button"
          className="pg-btn pg-btn-secondary"
          disabled={
            session.is_completed ||
            remaining === 0 ||
            session.session_type === 'KEYNOTE'
          }
          onClick={() => onAddCommunication(session)}
        >
          <Plus size={16} />
          Communication
        </button>

        <button
          type="button"
          className="pg-btn pg-btn-secondary"
          disabled={session.is_completed}
          onClick={() => onAddGuest(session)}
        >
          <Plus size={16} />
          Invite
        </button>
      </div>

    </article>
  )
}
