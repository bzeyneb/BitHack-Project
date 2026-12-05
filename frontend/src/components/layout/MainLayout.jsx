
import { useState, useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'

import { useAuth } from '../../auth/AuthContext'
import { getActiveWorkspace } from '../../auth/workspaceConfig'

import Sidebar from './Sidebar'
import Header from './Header'
import PublicHeader from './PublicHeader'

import './Layout.css'

export default function MainLayout() {
  const [isMenuOpen, setIsMenuOpen] = useState(false)

  const { user } = useAuth()
  const { pathname } = useLocation()

  const activeWorkspace = getActiveWorkspace(
    pathname,
    user
  )

  const isPublic = activeWorkspace?.id === 'public'

  const closeMenu = () => {
    setIsMenuOpen(false)
  }

  const toggleMenu = () => {
    setIsMenuOpen((previous) => !previous)
  }

  useEffect(() => {
    if (!isMenuOpen) return

    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setIsMenuOpen(false)
      }
    }

    window.addEventListener('keydown', handleKeyDown)

    return () => {
      window.removeEventListener(
        'keydown',
        handleKeyDown
      )
    }
  }, [isMenuOpen])

  const footer = (
    <footer className="scientia-footer">
      <span>
        Chinguett — Portail des manifestations scientifiques
      </span>

      <span>BitHack 2.0 · R6</span>
    </footer>
  )

  // PORTAIL PUBLIC

  if (isPublic) {
    return (
      <div className="scientia-public-layout">

        <PublicHeader />

        <main
          id="main-content"
          className="scientia-public-content"
        >
          <Outlet />
        </main>

        {footer}

      </div>
    )
  }

  // ESPACES PRIVES

  return (
    <div className="scientia-layout">

      {isMenuOpen && (
        <button
          type="button"
          className="scientia-overlay"
          onClick={closeMenu}
          aria-label="Fermer le menu de navigation"
        />
      )}

      <Sidebar
        isOpen={isMenuOpen}
        onNavigate={closeMenu}
      />

      <div className="scientia-main">

        <Header
          onMenuToggle={toggleMenu}
          isMenuOpen={isMenuOpen}
        />

        <main
          id="main-content"
          className="scientia-content"
        >
          <Outlet />
        </main>

        {footer}

      </div>
    </div>
  )
}
