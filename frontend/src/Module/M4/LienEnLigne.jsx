import { useState } from 'react'

export default function LienEnLigne({ jeton }) {
  const [copie, setCopie] = useState(false)
  const lien = `${window.location.origin}/rejoindre/${jeton}`

  const copier = async () => {
    try {
      await navigator.clipboard.writeText(lien)
      setCopie(true)
      setTimeout(() => setCopie(false), 2000)
    } catch {
      window.prompt('Copiez votre lien :', lien)
    }
  }

  return (
    <div style={{ margin: '16px 0', padding: 14, borderRadius: 10, background: '#eef2ff' }}>
      <strong style={{ display: 'block', marginBottom: 4 }}>Votre lien de connexion</strong>
      <p style={{ fontSize: 13, color: '#4b5563', margin: '0 0 10px' }}>
        Personnel : ne le partagez pas. Votre connexion confirme votre présence.
      </p>
      <a className="lien-recu" href={lien} target="_blank" rel="noreferrer">
        Rejoindre l'événement
      </a>
      <button
        type="button"
        onClick={copier}
        style={{ marginTop: 8, background: '#6b7280' }}
      >
        {copie ? 'Lien copié ✓' : 'Copier le lien'}
      </button>
    </div>
  )
}