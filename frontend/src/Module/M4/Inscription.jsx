import { useState, useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext'
import './Inscription.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'


function Inscription() {
  const { user, loading } = useAuth()
  const [categories, setCategories] = useState([])
  const [categorieId, setCategorieId] = useState('')
  const [envoye, setEnvoye] = useState(false)
  const [erreur, setErreur] = useState(null)
  const [reference, setReference] = useState(null)

  const [params] = useSearchParams()
  const wanted = params.get('event')
  const [evenements, setEvenements] = useState(null)
  const [choix, setChoix] = useState('')
  const [mode, setMode] = useState('ONSITE')
  const [consentement, setConsentement] = useState(false)
  const [places, setPlaces] = useState(null)
  const [attente, setAttente] = useState('')
  const [regime, setRegime] = useState('STANDARD')
  const [besoins, setBesoins] = useState('')

  const evenement =
    evenements?.find((e) => String(e.id) === choix) ||
    evenements?.find((e) => e.slug === wanted) ||
    evenements?.[0]
  const eventId = evenement?.id

  useEffect(() => {
    fetch(`${API}/m1/public/events/`)
      .then((r) => {
        if (!r.ok) throw new Error('Impossible de charger les manifestations')
        return r.json()
      })
      .then((data) => setEvenements(Array.isArray(data) ? data : data.results))
      .catch((e) => {
        setEvenements([])
        setErreur(e.message)
      })
  }, [])

  useEffect(() => {
    if (!eventId) return undefined
    let actif = true
    Promise.all(
      ['categories', 'availability'].map((nom) =>
        fetch(`${API}/payments/events/${eventId}/${nom}/`).then((r) => {
          if (!r.ok) throw new Error('Impossible de charger les catégories')
          return r.json()
        }),
      ),
    )
      .then(([liste, dispo]) => {
        if (!actif) return
        setCategories(liste)
        setCategorieId(liste.length > 0 ? String(liste[0].id) : '')
        setPlaces(dispo.onsite_remaining)
      })
      .catch((e) => actif && setErreur(e.message))
    return () => {
      actif = false
    }
  }, [eventId])

  const categorie = categories.find((c) => String(c.id) === categorieId)
  const prix =
    mode === 'ONLINE' && categorie?.online_price != null
      ? categorie.online_price
      : categorie?.price

  const handleSubmit = async (e) => {
  e.preventDefault()
  setErreur(null)
  try {
    const r = await fetch(`${API}/payments/events/${eventId}/register/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        full_name: user.full_name,
        email: user.email,
        category_id: Number(categorieId),
        attendance_mode: mode,
        consent: consentement,
        ...(mode === 'ONSITE' ? { diet: regime, special_needs: besoins } : {}),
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

  const rejoindreAttente = async () => {
    setErreur(null)
    setAttente('')
    if (!consentement) {
      setErreur('Le consentement est obligatoire.')
      return
    }
    try {
      const r = await fetch(`${API}/payments/events/${eventId}/waitlist/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ full_name: user.full_name, email: user.email, category_id: Number(categorieId), consent: consentement }),
      })
      const data = await r.json()
      if (!r.ok) {
        setErreur(data.error || 'Liste d’attente indisponible')
        return
      }
      setAttente(`Vous êtes sur la liste d’attente, position ${data.position}. Un e-mail vous préviendra.`)
    } catch {
      setErreur('Serveur injoignable')
    }
  }

  // Le paiement se fait sur la passerelle : aucune donnée de carte ici.
  const payer = async () => {
    setErreur(null)
    try {
      const r = await fetch(`${API}/payments/registrations/${reference}/checkout/`, { method: 'POST' })
      const data = await r.json()
      if (!r.ok) {
        setErreur(data.error || 'Passerelle indisponible : inscription conservée en attente.')
        return
      }
      window.location.assign(data.payment_url)
    } catch {
      setErreur('Passerelle indisponible : inscription conservée en attente de paiement.')
    }
  }

  if (evenements === null) return <p>Chargement...</p>
  if (!evenement) return <p>{erreur || 'Aucune manifestation ouverte aux inscriptions.'}</p>
  if (loading) return <p>Chargement...</p>
  if (!user) {
    return (
      <div className="inscription">
        <h2>Inscription</h2>
        <p>Connectez-vous pour vous inscrire. Pas encore de compte ? Créez-en un en quelques instants.</p>
        <Link className="btn-lien" to="/login" state={{ from: { pathname: '/inscription' } }}>
          Se connecter
        </Link>
        <Link className="btn-lien secondaire" to="/creer-compte">
          Créer un compte
        </Link>
      </div>
    )
  }

    if (envoye) {
    return (
      <div className="inscription">
        <h2>Inscription enregistrée</h2>
        <p>
          {user.full_name}, catégorie {categorie.label} : {prix} DA — {evenement.title}
        </p>
        <p><span className="statut attente">En attente de paiement</span></p>
        <p className="reference">Référence : {reference}</p>
        {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

        <p>
          <button type="button" onClick={payer}>
            Payer par carte CIB
          </button>
        </p>
      </div>
    )
  }

  return (
    <form className="inscription" onSubmit={handleSubmit}>
      <h2>Inscription</h2>

      <label htmlFor="evenement">Manifestation</label>
      <select
        id="evenement"
        value={String(evenement.id)}
        onChange={(e) => {
          setCategories([])
          setCategorieId('')
          setPlaces(null)
          setErreur(null)
          setAttente('')
          setChoix(e.target.value)
        }}
      >
        {evenements.map((e) => (
          <option key={e.id} value={e.id}>{e.title}</option>
        ))}
      </select>

      <label htmlFor="nom">Nom complet</label>
      <input id="nom" required readOnly value={user.full_name} />

      <label htmlFor="email">Email</label>
      <input id="email" type="email" required readOnly value={user.email} />

      <label htmlFor="categorie">Catégorie</label>
      <select id="categorie" value={categorieId} onChange={(e) => setCategorieId(e.target.value)}>
        {categories.map((c) => (
          <option key={c.id} value={c.id}>{c.label}</option>
        ))}
      </select>

      <label htmlFor="mode">Participation</label>
      <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)}>
        <option value="ONSITE" disabled={places === 0 || evenement.format === 'ONLINE'}>
          Présentiel{places === 0 ? ' (complet)' : ''}
        </option>
        <option value="ONLINE" disabled={evenement.format === 'ONSITE'}>En ligne</option>
      </select>
      {mode === 'ONSITE' && places !== null && <p>Places en présentiel restantes : {places}</p>}

      {mode === 'ONSITE' && (
        <>
          <label htmlFor="regime">Repas</label>
          <select id="regime" value={regime} onChange={(e) => setRegime(e.target.value)}>
            <option value="STANDARD">Standard</option>
            <option value="VEGETARIAN">Végétarien</option>
            <option value="GLUTEN_FREE">Sans gluten</option>
            <option value="DIABETIC">Diabétique</option>
          </select>

          <label htmlFor="besoins">Besoins particuliers (facultatif)</label>
          <input id="besoins" maxLength={300} value={besoins} onChange={(e) => setBesoins(e.target.value)} />
        </>
      )}

      <p className="tarif">
        {categorie
          ? <>Tarif : <strong>{prix} DA</strong></>
          : 'Aucune catégorie disponible pour cette manifestation.'}
      </p>

      <label style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
        <input
          type="checkbox"
          required
          style={{ width: 'auto' }}
          checked={consentement}
          onChange={(e) => setConsentement(e.target.checked)}
        />
        <span>J'accepte le traitement de mes données personnelles (loi 18-07).</span>
      </label>

      <p>Auteur externe ? <Link to="/creer-compte">Créer un compte</Link></p>
            {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

      <button type="submit" disabled={!categorie}>S'inscrire</button>
      {places === 0 && (
        <button type="button" disabled={!categorie} onClick={rejoindreAttente}>
          Présentiel complet : rejoindre la liste d'attente
        </button>
      )}
      {attente && <p role="status">{attente}</p>}

      <p style={{ textAlign: 'center' }}>
        Déjà inscrit ? <Link to="/mon-inscription">Retrouver mon inscription</Link>
      </p>
    </form>
  )
}

export default Inscription
