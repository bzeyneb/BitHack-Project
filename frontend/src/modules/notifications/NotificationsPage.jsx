import { useEffect, useState } from 'react'
import { getNotifications, markAllRead, markRead } from './api'
import './notifications.css'

const formatDate = (value) =>
  new Date(value).toLocaleString('fr-FR', { timeZone: 'Africa/Algiers' })

export default function NotificationsPage() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true

    getNotifications()
      .then((result) => {
        if (!active) return
        setData(result)
        setError('')
      })
      .catch((err) => {
        if (active) setError(err.message)
      })

    return () => {
      active = false
    }
  }, [version])

  async function run(action) {
    try {
      await action()
      setVersion((value) => value + 1)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <section className="notif-page">
      <header className="notif-header">
        <div>
          <h1>Notifications</h1>
          {data && <p>{data.unread_count} non lue(s)</p>}
        </div>

        <button
          type="button"
          onClick={() => run(markAllRead)}
          disabled={!data || data.unread_count === 0}
        >
          Tout marquer comme lu
        </button>
      </header>

      {error && <p role="alert">{error}</p>}
      {!data && !error && <p role="status">Chargement…</p>}
      {data && data.results.length === 0 && <p>Aucune notification.</p>}

      <ul className="notif-list">
        {data?.results.map((item) => (
          <li key={item.id} className={item.is_read ? '' : 'is-unread'}>
            <div>
              <small>
                {item.type_label} · {formatDate(item.created_at)}
              </small>
              <strong>{item.title}</strong>
              <p>{item.message}</p>
            </div>

            {!item.is_read && (
              <button type="button" onClick={() => run(() => markRead(item.id))}>
                Marquer comme lu
              </button>
            )}
          </li>
        ))}
      </ul>
    </section>
  )
}
