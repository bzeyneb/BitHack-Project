import { useState, useEffect } from 'react'
import { Outlet } from 'react-router-dom'

import Sidebar from './Sidebar'
import Header from './Header'
import './Layout.css'

export default function MainLayout() {
  const [isMenuOpen, setIsMenuOpen] = useState(false)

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

        <footer className="scientia-footer">
          <span>
            Scientia — Portail des manifestations scientifiques
          </span>

          <span>BitHack 2.0 · R6</span>
        </footer>
      </div>
    </div>
  )
}