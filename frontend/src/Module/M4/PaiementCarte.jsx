import { useState } from 'react'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'

const formaterPrix = (prix) => (Number(prix) === 0 ? 'Gratuit' : `${prix} DA`)

// Formulaire de paiement par carte (simulation CIB) pour une inscription existante.
export default function PaiementCarte({ reference, montant, onPaid }) {
  const [carte, setCarte] = useState('')
  const [expiration, setExpiration] = useState('')
  const [cvv, setCvv] = useState('')
  const [erreur, setErreur] = useState(null)
  const [enCours, setEnCours] = useState(false)

  const payer = async (outcome) => {
    setEnCours(true)
    try {
      const r = await fetch(`${API}/api/payments/registrations/${reference}/pay/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ outcome }),
      })
      const data = await r.json().catch(() => ({}))
      if (!r.ok) {
        setErreur(data.error || 'Erreur de paiement')
        return
      }
      if (data.status === 'FAILED') {
        setErreur('Paiement refusé. Vous pouvez réessayer.')
        return
      }
      onPaid()
    } catch {
      setErreur('Serveur injoignable')
    } finally {
      setEnCours(false)
    }
  }

  const valider = (e) => {
    e.preventDefault()
    setErreur(null)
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
    const finDuMois = new Date(annee, mois, 0, 23, 59, 59)
    if (mois < 1 || mois > 12 || finDuMois < new Date()) {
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

  return (
    <form onSubmit={valider}>
      {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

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
          setExpiration(chiffres.length > 2 ? `${chiffres.slice(0, 2)}/${chiffres.slice(2)}` : chiffres)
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

      {/* <p style={{ fontSize: 13, color: '#6b7280' }}>
        Simulation : la carte 4000 0000 0000 0002 est refusée, toute autre carte est acceptée.
      </p> */}

      <button type="submit" disabled={enCours}>
        {enCours ? 'Paiement en cours…' : `Payer ${formaterPrix(montant)}`}
      </button>
    </form>
  )
}