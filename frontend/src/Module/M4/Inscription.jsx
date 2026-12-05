import { useState, useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import './Inscription.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'


function Inscription() {
  const [categories, setCategories] = useState([])
  const [categorieId, setCategorieId] = useState('')
  const [nom, setNom] = useState('')
  const [email, setEmail] = useState('')
  const [envoye, setEnvoye] = useState(false)
  const [erreur, setErreur] = useState(null)
  const [reference, setReference] = useState(null)
  const [paiement, setPaiement] = useState(null)
  const [carte, setCarte] = useState('')
  const [expiration, setExpiration] = useState('')
  const [cvv, setCvv] = useState('')

  const [params] = useSearchParams()
  const wanted = params.get('event')
  const [evenements, setEvenements] = useState(null)
  const [choix, setChoix] = useState('')
  const [mode, setMode] = useState('ONSITE')
  const [consentement, setConsentement] = useState(false)
  const [places, setPlaces] = useState(null)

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

  const handleSubmit = async (e) => {
  e.preventDefault()
  setErreur(null)
  try {
    const r = await fetch(`${API}/payments/events/${eventId}/register/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        full_name: nom,
        email: email,
        category_id: Number(categorieId),
        attendance_mode: mode,
        consent: consentement,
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

  const payer = async (outcome) => {
    setErreur(null)
    try {
      const r = await fetch(`${API}/payments/registrations/${reference}/pay/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ outcome }),
      })
      const data = await r.json()
      if (!r.ok) {
        setErreur(data.error || 'Erreur de paiement')
        return
      }
      setPaiement(data.payment_status)
      if (data.status === 'FAILED') {
        setErreur('Paiement refusé. Vous pouvez réessayer.')
      }
    } catch {
      setErreur('Serveur injoignable')
    }
  }

    const payerParCarte = (e) => {
    e.preventDefault()
    const numero = carte.replace(/\s/g, '')
    if (!/^\d{16}$/.test(numero)) {
      setErreur('Numéro de carte invalide (16 chiffres)')
      return
    }
        const m = expiration.match(/^(\d{2})\/(\d{2})$/)
    if (!m) {
      setErreur("Expiration invalide (format MM/AA)")
      return
    }
    const mois = Number(m[1])
    const annee = 2000 + Number(m[2])
    const maintenant = new Date()
    const finDuMois = new Date(annee, mois, 0, 23, 59, 59)
    if (mois < 1 || mois > 12 || finDuMois < maintenant) {
      setErreur('Carte expirée ou date invalide')
      return
    }
        if (!/^\d{3,4}$/.test(cvv)) {
      setErreur('Code CVV invalide (3 ou 4 chiffres)')
      return
    }
    // Carte de test refusée : 4000 0000 0000 0002
    payer(numero === '4000000000000002' ? 'fail' : 'success')
  }

  if (evenements === null) return <p>Chargement...</p>
  if (!evenement) return <p>{erreur || 'Aucune manifestation ouverte aux inscriptions.'}</p>

    if (envoye) {
    return (
      <div className="inscription">
        <h2>Inscription enregistrée</h2>
        <p>
          {nom}, catégorie {categorie.label} : {categorie.price} DA — {evenement.title}
        </p>
        <p>
          <span
            className={`statut ${
              paiement === 'PAID' ? 'paye' : paiement === 'FAILED' ? 'echec' : 'attente'
            }`}
          >
            {paiement === 'PAID' ? 'Payé' : paiement === 'FAILED' ? 'Paiement échoué' : 'En attente de paiement'}
          </span>
        </p>
        <p className="reference">Référence : {reference}</p>

                {paiement === 'PAID' && (
          <>
            <a
              className="lien-recu"
              href={`${API}/payments/registrations/${reference}/receipt/`}
              target="_blank"
              rel="noreferrer"
            >
              Télécharger le reçu (PDF)
            </a>
            <a
              className="lien-recu"
              href={`${API}/payments/registrations/${reference}/badge/`}
              target="_blank"
              rel="noreferrer"
              style={{ background: '#1f3a5f' }}
            >
              Télécharger le badge (PDF)
            </a>
          </>
        )}

        {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

        {paiement !== 'PAID' && (
          <form onSubmit={payerParCarte}>
            <label htmlFor="carte">Numéro de carte</label>
            <input
              id="carte"
              required
              inputMode="numeric"
              placeholder="1234 5678 9012 3456"
              value={carte}
              onChange={(e) => setCarte(e.target.value)}
            />

            <label htmlFor="expiration">Expiration</label>
            <input
              id="expiration"
              required
              placeholder="MM/AA"
              value={expiration}
                            maxLength={5}
              onChange={(e) => {
                const chiffres = e.target.value.replace(/\D/g, '').slice(0, 4)
                setExpiration(
                  chiffres.length > 2 ? `${chiffres.slice(0, 2)}/${chiffres.slice(2)}` : chiffres
                )
              }}
            />

            <label htmlFor="cvv">Code (CVV)</label>
            <input
              id="cvv"
              required
              type="password"
              inputMode="numeric"
              maxLength={4}
              value={cvv}
              onChange={(e) => setCvv(e.target.value)}
            />

            <p style={{ fontSize: 13, color: '#6b7280' }}>
              Simulation : la carte 4000 0000 0000 0002 est refusée, toute autre carte est acceptée.
            </p>

            <button type="submit">Payer {categorie.price} DA</button>
          </form>
        )}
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
          setChoix(e.target.value)
        }}
      >
        {evenements.map((e) => (
          <option key={e.id} value={e.id}>{e.title}</option>
        ))}
      </select>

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

      <label htmlFor="mode">Participation</label>
      <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)}>
        <option value="ONSITE" disabled={places === 0}>
          Présentiel{places === 0 ? ' (complet)' : ''}
        </option>
        <option value="ONLINE">En ligne</option>
      </select>
      {places !== null && <p>Places en présentiel restantes : {places}</p>}

      <p className="tarif">
        {categorie
          ? <>Tarif : <strong>{categorie.price} DA</strong></>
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
    </form>
  )
}

export default Inscription
