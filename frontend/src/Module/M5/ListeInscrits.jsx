import { useState, useEffect, useCallback, useRef } from 'react'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'

const STATUTS = { PAID: 'Payé', PENDING: 'En attente', FAILED: 'Échec' }

function ListeInscrits({ token, onExpire }) {
  const [evenements, setEvenements] = useState([])
  const [evenementId, setEvenementId] = useState('')
  const [donnees, setDonnees] = useState(null)
  const [erreur, setErreur] = useState(null)
  const expireRef = useRef(onExpire)
  useEffect(() => {
    expireRef.current = onExpire
  }, [onExpire])

  const appeler = useCallback(
    async (chemin) => {
      const r = await fetch(`${API}${chemin}`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (r.status === 401) {
        expireRef.current()
        throw new Error('expire')
      }
      return r
    },
    [token]
  )

  useEffect(() => {
    appeler('/api/payments/ats/events/')
      .then((r) => r.json())
      .then((liste) => {
        setEvenements(liste)
        if (liste.length) setEvenementId(String(liste[0].id))
      })
      .catch((e) => {
        if (e.message !== 'expire') setErreur('Serveur injoignable')
      })
  }, [appeler])

  const charger = useCallback(async () => {
    if (!evenementId) return
    setErreur(null)
    try {
      const r = await appeler(`/api/payments/ats/events/${evenementId}/registrations/`)
      const d = await r.json()
      if (!r.ok) {
        setErreur(d.error || 'Chargement impossible')
        return
      }
      setDonnees(d)
    } catch (e) {
      if (e.message !== 'expire') setErreur('Serveur injoignable')
    }
  }, [evenementId, appeler])

  useEffect(() => {
    // chargement des données au montage : le setState est voulu ici
    // eslint-disable-next-line react-hooks/set-state-in-effect
    charger()
  }, [charger])

  const exporter = async () => {
    try {
      const r = await appeler(`/api/payments/ats/events/${evenementId}/export/`)
      if (!r.ok) {
        setErreur('Export impossible')
        return
      }
      const blob = await r.blob()
      const url = URL.createObjectURL(blob)
      const lien = document.createElement('a')
      lien.href = url
      lien.download = `inscrits-evenement-${evenementId}.csv`
      lien.click()
      URL.revokeObjectURL(url)
    } catch (e) {
      if (e.message !== 'expire') setErreur('Serveur injoignable')
    }
  }

  if (evenements.length === 0 && !erreur) {
    return <p>Aucun événement ne vous est affecté.</p>
  }

  return (
    <div>
      {evenements.length > 1 && (
        <select value={evenementId} onChange={(e) => setEvenementId(e.target.value)}>
          {evenements.map((ev) => (
            <option key={ev.id} value={ev.id}>{ev.title}</option>
          ))}
        </select>
      )}
      {evenements.length === 1 && <p style={{ fontWeight: 600 }}>{evenements[0].title}</p>}

      {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

      {donnees && (
        <>
          <p>
            <strong>{donnees.stats.present}</strong> présents sur{' '}
            <strong>{donnees.stats.registered}</strong> inscrits
            {' '}({donnees.stats.paid} payés)
          </p>

          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" onClick={charger}>Actualiser</button>
            <button type="button" onClick={exporter}>Exporter CSV</button>
          </div>

          <div style={{ overflowX: 'auto', marginTop: 12 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
              <thead>
                <tr style={{ textAlign: 'left' }}>
                  <th>Nom</th>
                  <th>Catégorie</th>
                  <th>Paiement</th>
                  <th>Présence</th>
                </tr>
              </thead>
              <tbody>
                {donnees.registrations.map((r) => (
                  <tr key={r.reference} style={{ borderTop: '1px solid #e5e7eb' }}>
                    <td>{r.full_name}</td>
                    <td>{r.category}</td>
                    <td>{STATUTS[r.payment_status] || r.payment_status}</td>
                    <td>{r.present ? 'Présent' : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

export default ListeInscrits