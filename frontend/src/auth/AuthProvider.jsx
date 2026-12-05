
import { useEffect, useState } from 'react'

import { AuthContext } from './AuthContext'

import {
  getCurrentUser,
  logoutUser,
} from '../modules/M1/api'

export default function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [loggingOut, setLoggingOut] = useState(false)
  const [loggedOut, setLoggedOut] = useState(false)

  useEffect(() => {
    let active = true

    async function checkSession() {
      try {
        const data = await getCurrentUser()

        if (active) {
          setUser(data)
        }
      } catch (err) {
        if (active) {
          setUser(null)

          if (!err.message.includes('401')) {
            setError(err.message)
          }
        }
      } finally {
        if (active) {
          setLoading(false)
        }
      }
    }

    checkSession()

    return () => {
      active = false
    }
  }, [])

  function handleLogin(data) {
    setUser(data)
    setLoggedOut(false)
    setError('')
  }

  async function handleLogout() {
    if (loggingOut) return

    setLoggingOut(true)
    setError('')

    try {
      await logoutUser()
      // La page quittée ne doit pas être proposée au compte suivant.
      setLoggedOut(true)
      setUser(null)
    } catch (err) {
      setError(err.message)
      throw err
    } finally {
      setLoggingOut(false)
    }
  }

  const roles = user?.roles || []

  function hasRole(...allowedRoles) {
    return allowedRoles.some(
      (role) => roles.includes(role)
    )
  }

  return (
    <AuthContext.Provider
      value={{
        user,
        roles,
        loading,
        error,
        loggingOut,
        loggedOut,
        isAuthenticated: Boolean(user),
        hasRole,
        handleLogin,
        handleLogout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}
