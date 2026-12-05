import { useState, useEffect } from 'react'
import './Inscription.css'
import LienEnLigne from './LienEnLigne'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'
const EVENT_ID = Number(new URLSearchParams(window.location.search).get('event')) || 1

const formaterPrix = (prix) => (Number(prix) === 0 ? 'Gratuit' : `${prix} DA`)

function Inscription() {
  const [categories, setCategories] = useState([])
  const [categorieId, setCategorieId] = useState('')
  const [nom, setNom] = useState('')
  const [email, setEmail] = useState('')
  const [mode, setMode] = useState('ONSITE')
  const [consentement, setConsentement] = useState(false)
  const [envoye, setEnvoye] = useState(false)
  const [erreur, setErreur] = useState(null)
  const [reference, setReference] = useState(null)
  const [jeton, setJeton] = useState(null)
  const [montant, setMontant] = useState(null)
  const [paiement, setPaiement] = useState(null)
  const [carte, setCarte] = useState('')
  const [expiration, setExpiration] = useState('')
  const [cvv, setCvv] = useState('')

  useEffect(() => {
    fetch(`${API}/api/payments/events/${EVENT_ID}/categories/`)
      .then((r) => {
        if (!r.ok) throw new Error('Impossible de charger les catégories')
        return r.json()
      })
      .then((data) => {
        setCategories(data)
        if (data.length > 0) setCategorieId(String(data[0].id))
        else setErreur("Aucune inscription n'est ouverte pour cet événement")
      })
      .catch((e) => setErreur(e.message))
  }, [])

  const categorie = categories.find((c) => String(c.id) === categorieId)
  const prixAffiche = categorie
    ? mode === 'ONLINE'
      ? categorie.online_price ?? categorie.price
      : categorie.price
    : null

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
          mode: mode,
          consent: consentement,
        }),
      })
      const data = await r.json()
      if (!r.ok) {
        if (data.waitlist) {
          window.location.href = `/liste-attente?event=${EVENT_ID}&complet=1`
          return
        }
        setErreur(data.error || "Erreur d'inscription")
        return
      }
      setReference(data.reference)
      setJeton(data.personal_token || null)
      setMontant(data.amount)
      setPaiement(data.payment_status)
      setEnvoye(true)
    } catch {
      setErreur('Serveur injoignable')
    }
  }

  const payer = async (outcome) => {
    setErreur(null)
    try {
      const r = await fetch(`${API}/api/payments/registrations/${reference}/pay/`, {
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
      setErreur('Expiration invalide (format MM/AA)')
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

  if (categories.length === 0 && !erreur) return <p>Chargement...</p>
  if (categories.length === 0 && erreur) return <p>Erreur : {erreur}</p>

  if (envoye) {
    const statutClasse = paiement === 'PAID' ? 'paye' : paiement === 'FAILED' ? 'echec' : 'attente'
    const statutTexte =
      paiement === 'PAID' ? 'Payé' : paiement === 'FAILED' ? 'Paiement échoué' : 'En attente de paiement'
    return (
      <div className="inscription">
        <p className="insc-surtitre">Inscription enregistrée</p>
        <h1>{paiement === 'PAID' ? 'Merci, vous êtes inscrit(e)' : 'Finalisez votre paiement'}</h1>
        <p className="insc-sous">Conservez votre référence pour retrouver votre inscription.</p>

        <div className="recap">
          <div><span>Participant</span><strong>{nom}</strong></div>
          <div><span>Catégorie</span><strong>{categorie.label}</strong></div>
          <div>
            <span>Participation</span>
            <strong>{mode === 'ONLINE' ? 'En ligne' : 'En présentiel'}</strong>
          </div>
          <div><span>Montant</span><strong>{formaterPrix(montant)}</strong></div>
          <div><span>Statut</span><span className={`statut ${statutClasse}`}>{statutTexte}</span></div>
        </div>
        <p className="reference">Référence : {reference}</p>

        {paiement === 'PAID' && (
          <div className="insc-actions">
            <a
              className="lien-recu"
              href={`${API}/api/payments/registrations/${reference}/receipt/`}
              target="_blank"
              rel="noreferrer"
            >
              Télécharger le reçu (PDF)
            </a>
            <a
              className="lien-recu secondaire"
              href={`${API}/api/payments/registrations/${reference}/badge/`}
              target="_blank"
              rel="noreferrer"
            >
              Télécharger le badge (PDF)
            </a>
          </div>
        )}

        {paiement === 'PAID' && jeton && <LienEnLigne jeton={jeton} />}

        {erreur && <p role="alert">{erreur}</p>}

        {paiement !== 'PAID' && (
          <form onSubmit={payerParCarte}>
            <h2 className="insc-titre-paiement">Paiement par carte CIB</h2>

            <label htmlFor="carte">Numéro de carte</label>
            <input
              id="carte"
              required
              inputMode="numeric"
              placeholder="1234 5678 9012 3456"
              value={carte}
              onChange={(e) => setCarte(e.target.value)}
            />

            <div className="insc-ligne">
              <div>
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
              </div>
              <div>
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
              </div>
            </div>

            {import.meta.env.DEV && (
              <p className="discret">
                Simulation : la carte 4000 0000 0000 0002 est refusée, toute autre carte est acceptée.
              </p>
            )}

            <button type="submit">Payer {formaterPrix(montant)}</button>
          </form>
        )}
      </div>
    )
  }

  return (
    <form className="inscription" onSubmit={handleSubmit}>
      <p className="insc-surtitre">Inscription</p>
      <h1>Rejoindre l'événement</h1>
      <p className="insc-sous">Remplissez le formulaire, puis réglez par carte CIB.</p>

      <label htmlFor="nom">Nom complet</label>
      <input id="nom" required value={nom} onChange={(e) => setNom(e.target.value)} />

      <label htmlFor="email">Email</label>
      <input
        id="email"
        type="email"
        required
        value={email}
        onChange={(e) => setEmail(e.target.value)}
      />

      <div className="insc-ligne">
        <div>
          <label htmlFor="categorie">Catégorie</label>
          <select id="categorie" value={categorieId} onChange={(e) => setCategorieId(e.target.value)}>
            {categories.map((c) => (
              <option key={c.id} value={c.id}>{c.label}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="mode">Mode de participation</label>
          <select id="mode" value={mode} onChange={(e) => setMode(e.target.value)}>
            <option value="ONSITE">En présentiel</option>
            <option value="ONLINE">En ligne</option>
          </select>
        </div>
      </div>

      <p className="tarif">
        <span>Tarif</span> <strong>{formaterPrix(prixAffiche)}</strong>
      </p>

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

      {erreur && <p role="alert">{erreur}</p>}

      <button type="submit">S'inscrire</button>

      <p className="insc-pied">
        Déjà inscrit ? <a href="/mon-inscription">Retrouver mon inscription</a>
      </p>
    </form>
  )
}

export default Inscription