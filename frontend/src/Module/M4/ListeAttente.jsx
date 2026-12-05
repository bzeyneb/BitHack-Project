import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import './Inscription.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'

const date = (iso) =>
  new Date(iso).toLocaleString('fr-FR', { dateStyle: 'long', timeStyle: 'short' })

// Page de la liste d'attente (IN-05) :
//  - /liste-attente?event=1            : s'inscrire sur la liste quand la capacité est atteinte ;
//  - /liste-attente?event=1&token=...  : lien reçu par e-mail, confirmer la place réservée.
function ListeAttente() {
  const navigate = useNavigate()
  const parametres = new URLSearchParams(window.location.search)
  const eventId = Number(parametres.get('event')) || 1
  const jeton = parametres.get('token')

  const [categories, setCategories] = useState([])
  const [categorieId, setCategorieId] = useState('')
  const [nom, setNom] = useState('')
  const [email, setEmail] = useState('')
  const [consentement, setConsentement] = useState(false)
  const [position, setPosition] = useState(null)
  const [invitation, setInvitation] = useState(null)
  const [erreur, setErreur] = useState(null)

  useEffect(() => {
    if (jeton) {
      fetch(`${API}/api/payments/waitlist/${jeton}/`)
        .then((r) => r.json())
        .then(setInvitation)
        .catch(() => setInvitation({ valid: false }))
      return
    }
    fetch(`${API}/api/payments/events/${eventId}/categories/`)
      .then((r) => r.json())
      .then((data) => {
        setCategories(data)
        if (data.length > 0) setCategorieId(String(data[0].id))
      })
      .catch(() => setErreur('Impossible de charger les catégories'))
  }, [eventId, jeton])

  const envoyer = async (url, corps, apres) => {
    setErreur(null)
    try {
      const r = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(corps),
      })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) {
        setErreur(d.error || "L'opération a échoué")
        return
      }
      apres(d)
    } catch {
      setErreur('Serveur injoignable')
    }
  }

  const rejoindre = (e) => {
    e.preventDefault()
    envoyer(
      `${API}/api/payments/events/${eventId}/waitlist/`,
      { full_name: nom, email, category_id: Number(categorieId), consent: consentement },
      (d) => setPosition(d.position)
    )
  }

  const confirmer = (e) => {
    e.preventDefault()
    envoyer(
      `${API}/api/payments/events/${invitation.event_id}/register/`,
      {
        full_name: invitation.full_name,
        email: invitation.email,
        category_id: invitation.category_id,
        mode: 'ONSITE',
        consent: consentement,
        waitlist_token: jeton,
      },
      (d) => navigate(`/mon-inscription/${d.reference}`)
    )
  }

  const consentementCase = (
    <label className="consentement" htmlFor="consentement">
      <input
        id="consentement"
        type="checkbox"
        required
        checked={consentement}
        onChange={(e) => setConsentement(e.target.checked)}
      />
      <span>
        J'accepte que mes données personnelles soient traitées pour la gestion de mon
        inscription à cet événement (loi 18-07).
      </span>
    </label>
  )

  // --- Lien reçu par e-mail ---
  if (jeton) {
    if (!invitation) return <p>Chargement...</p>
    if (!invitation.valid) {
      return (
        <div className="inscription">
          <h2>Place non disponible</h2>
          <p>
            Ce lien a expiré ou a déjà été utilisé. Si des places se libèrent, la personne
            suivante de la liste d'attente sera prévenue.
          </p>
        </div>
      )
    }
    return (
      <form className="inscription" onSubmit={confirmer}>
        <h2>Une place vous est réservée</h2>
        <p>
          {invitation.full_name}, une place en présentiel est disponible pour{' '}
          <strong>{invitation.event}</strong> (catégorie {invitation.category}).
        </p>
        <p style={{ color: '#6b7280', fontSize: 14 }}>
          Elle vous est réservée jusqu'au {date(invitation.expires_at)}.
        </p>
        {consentementCase}
        {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}
        <button type="submit">Confirmer mon inscription</button>
      </form>
    )
  }

  // --- Inscription sur la liste d'attente ---
  if (position !== null) {
    return (
      <div className="inscription">
        <h2>Vous êtes sur la liste d'attente</h2>
        <p>
          Votre position : <strong>{position}</strong>
        </p>
        <p style={{ color: '#6b7280', fontSize: 14 }}>
          Si une place se libère, vous recevrez un e-mail à {email}. La place vous sera
          réservée pendant 48 heures.
        </p>
      </div>
    )
  }

  return (
    <form className="inscription" onSubmit={rejoindre}>
      <h2>Liste d'attente</h2>
      <p style={{ color: '#6b7280', fontSize: 14 }}>
        {parametres.get('complet')
          ? 'Les inscriptions en présentiel sont complètes. '
          : ''}
        Laissez vos coordonnées : vous serez prévenu par e-mail dès qu'une place se libère.
        Vous pouvez aussi vous inscrire en ligne.
      </p>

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

      {consentementCase}

      {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

      <button type="submit">Me mettre sur la liste d'attente</button>

      <p style={{ fontSize: 14, color: '#6b7280', textAlign: 'center', marginTop: 16 }}>
        <a href={`/inscription?event=${eventId}`}>Retour à l'inscription</a>
      </p>
    </form>
  )
}

export default ListeAttente