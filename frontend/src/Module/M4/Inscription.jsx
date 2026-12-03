import { useState } from 'react'

const TARIFS = {
  presentateur: 5000,
  auditeur: 3000,
  etudiant: 1500,
}

const LABELS = {
  presentateur: 'Présentateur',
  auditeur: 'Auditeur',
  etudiant: 'Étudiant',
}

function Inscription() {
  const [categorie, setCategorie] = useState('auditeur')
  const [nom, setNom] = useState('')
  const [email, setEmail] = useState('')
  const [envoye, setEnvoye] = useState(false)

  const handleSubmit = (e) => {
    e.preventDefault()
    setEnvoye(true)
  }

  if (envoye) {
    return (
      <div>
        <h2>Inscription enregistrée</h2>
        <p>
          {nom}, catégorie {LABELS[categorie]} : {TARIFS[categorie]} DA
        </p>
        <p>Statut : en attente de paiement</p>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit}>
      <h2>Inscription</h2>

      <label htmlFor="nom">Nom complet</label>
      <input id="nom" required value={nom} onChange={(e) => setNom(e.target.value)} />

      <label htmlFor="email">Email</label>
      <input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />

      <label htmlFor="categorie">Catégorie</label>
      <select id="categorie" value={categorie} onChange={(e) => setCategorie(e.target.value)}>
        {Object.keys(TARIFS).map((c) => (
          <option key={c} value={c}>{LABELS[c]}</option>
        ))}
      </select>

      <p>Tarif : <strong>{TARIFS[categorie]} DA</strong></p>

      <button type="submit">S'inscrire</button>
    </form>
  )
}

export default Inscription