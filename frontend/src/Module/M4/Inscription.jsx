import { useState, useEffect } from 'react'
import './Inscription.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'
const EVENT_ID = 1


function Inscription() {
  const [categories, setCategories] = useState([])
  const [categorieId, setCategorieId] = useState('')
  const [nom, setNom] = useState('')
  const [email, setEmail] = useState('')
  const [envoye, setEnvoye] = useState(false)
  const [erreur, setErreur] = useState(null)
  const [reference, setReference] = useState(null)

  useEffect(() => {
    fetch(`${API}/api/payments/events/${EVENT_ID}/categories/`)
      .then((r) => {
        if (!r.ok) throw new Error('Impossible de charger les catégories')
        return r.json()
      })
      .then((data) => {
        setCategories(data)
        if (data.length > 0) setCategorieId(String(data[0].id))
      })
      .catch((e) => setErreur(e.message))
  }, [])

  const categorie = categories.find((c) => String(c.id) === categorieId)

  const handleSubmit = async (e) => {
  e.preventDefault()
  setErreur(null)
  try {
    const r = await fetch(`${API}/api/payments/events/${EVENT_ID}/register/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        full_name: nom,
        email: email,
        category_id: Number(categorieId),
      }),
    })
    const data = await r.json()
    if (!r.ok) {
      setErreur(data.error || "Erreur d'inscription")
      return
    }
    setReference(data.reference)
    setEnvoye(true)
  } catch {
    setErreur('Serveur injoignable')
  }
}

  if (categories.length === 0 && !erreur) return <p>Chargement...</p>
  if (categories.length === 0 && erreur) return <p>Erreur : {erreur}</p>
 

  if (envoye) {
    return (
      <div>
        <h2>Inscription enregistrée</h2>
        <p>
          {nom}, catégorie {categorie.label} : {categorie.price} DA
        </p>
        <p>Statut : en attente de paiement</p>
        <p>Référence : {reference}</p>
      </div>
    )
  }

  return (
    <form className="inscription" onSubmit={handleSubmit}>
      <h2>Inscription</h2>

      <label htmlFor="nom">Nom complet</label>
      <input id="nom" required value={nom} onChange={(e) => setNom(e.target.value)} />

      <label htmlFor="email">Email</label>
      <input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />

      <label htmlFor="categorie">Catégorie</label>
      <select id="categorie" value={categorieId} onChange={(e) => setCategorieId(e.target.value)}>
        {categories.map((c) => (
          <option key={c.id} value={c.id}>{c.label}</option>
        ))}
      </select>

      <p className="tarif">Tarif : <strong>{categorie.price} DA</strong></p>
            {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

      <button type="submit">S'inscrire</button>
    </form>
  )
}

export default Inscription