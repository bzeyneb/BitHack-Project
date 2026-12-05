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
    <div className="insc-lien">
      <strong>Votre lien de connexion</strong>
      <p>Personnel : ne le partagez pas. Votre connexion confirme votre présence.</p>
      <a className="lien-recu" href={lien} target="_blank" rel="noreferrer">
        Rejoindre l'événement
      </a>
      <button type="button" className="secondaire" onClick={copier}>
        {copie ? 'Lien copié ✓' : 'Copier le lien'}
      </button>
    </div>
  )
}