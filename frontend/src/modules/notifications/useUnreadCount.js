import { useEffect, useState } from 'react'
import { CHANGED_EVENT, getNotifications } from './api'

const REFRESH_MS = 20000

export default function useUnreadCount(userId) {
  const [state, setState] = useState({ userId: null, count: 0 })

  useEffect(() => {
    if (!userId) return undefined

    let active = true

    function refresh() {
      getNotifications()
        .then((data) => {
          if (active) setState({ userId, count: data.unread_count })
        })
        .catch(() => {
          // Le compteur sera relu au prochain passage.
        })
    }

    refresh()
    const timer = setInterval(refresh, REFRESH_MS)
    window.addEventListener(CHANGED_EVENT, refresh)

    return () => {
      active = false
      clearInterval(timer)
      window.removeEventListener(CHANGED_EVENT, refresh)
    }
  }, [userId])

  return userId && state.userId === userId ? state.count : 0
}
