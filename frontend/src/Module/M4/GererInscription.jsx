import { useCallback, useEffect, useState } from 'react'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'

const boite = {
  marginTop: 20,
  padding: 14,
  borderRadius: 10,
  border: '1px solid #d9dee6',
  background: '#fff',
}
const discret = { fontSize: 13, color: '#6b7280', margin: '4px 0 0' }

// Hébergement en résidence universitaire (IN-06) et annulation de l'inscription (IN-05).
export default function GererInscription({ data, onChange }) {
  const base = `${API}/api/payments/registrations/${data.reference}`
  const [loge, setLoge] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [confirmer, setConfirmer] = useState(false)
  const [occupe, setOccupe] = useState(false)

  const charger = useCallback(() => {
    fetch(`${base}/lodging/`)
      .then((r) => (r.ok ? r.json() : null))
      .then(setLoge)
      .catch(() => setLoge(null))
  }, [base])

  // recharge quand le paiement change : l'hébergement s'ouvre une fois l'inscription payée
  useEffect(() => {
    charger()
  }, [charger, data.payment_status])

  const appeler = async (url, options, apres) => {
    setErreur(null)
    setOccupe(true)
    try {
      const r = await fetch(url, options)
      const d = await r.json().catch(() => ({}))
      if (!r.ok) {
        setErreur(d.error || 'Opération impossible')
        return
      }
      apres(d)
    } catch {
      setErreur('Serveur injoignable')
    } finally {
      setOccupe(false)
    }
  }

  const reserver = (id) =>
    appeler(
      `${base}/lodging/`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lodging_id: id }),
      },
      setLoge
    )

  const liberer = () => appeler(`${base}/lodging/`, { method: 'DELETE' }, setLoge)

  const annuler = () =>
    appeler(`${base}/cancel/`, { method: 'POST' }, () => {
      setConfirmer(false)
      onChange()
    })

  const afficherHebergement = loge && data.mode !== 'ONLINE'
  const peutAnnuler = !data.present && !data.cancelled

  return (
    <>
      {afficherHebergement && (
        <section style={boite} aria-label="Hébergement">
          <strong>Hébergement en résidence universitaire</strong>
          {loge.options.length === 0 ? (
            <p style={discret}>Hébergement non disponible pour cet événement.</p>
          ) : !loge.eligible ? (
            <p style={discret}>{loge.reason}</p>
          ) : (
            <>
              <p style={discret}>Places limitées. Vous pouvez changer ou annuler à tout moment.</p>
              {loge.options.map((o) => {
                const choisi = loge.booking && loge.booking.lodging_id === o.id
                return (
                  <div
                    key={o.id}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 12,
                      marginTop: 10,
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 600 }}>{o.name}</div>
                      <div style={discret}>
                        {o.description && `${o.description} · `}
                        {o.available > 0 ? `${o.available} place(s) restante(s)` : 'Complet'}
                      </div>
                    </div>
                    {choisi ? (
                      <span className="statut paye">Réservé</span>
                    ) : (
                      <button
                        type="button"
                        disabled={occupe || o.available === 0}
                        onClick={() => reserver(o.id)}
                      >
                        {loge.booking ? 'Choisir' : 'Réserver'}
                      </button>
                    )}
                  </div>
                )
              })}
              {loge.booking && (
                <button
                  type="button"
                  disabled={occupe}
                  onClick={liberer}
                  style={{ marginTop: 12, background: '#6b7280' }}
                >
                  Annuler ma réservation
                </button>
              )}
            </>
          )}
        </section>
      )}

      {peutAnnuler && (
        <section style={boite} aria-label="Annulation">
          <strong>Annuler mon inscription</strong>
          {!confirmer ? (
            <>
              <p style={discret}>
                Votre place sera proposée à la personne suivante de la liste d'attente.
              </p>
              <button
                type="button"
                onClick={() => setConfirmer(true)}
                style={{ marginTop: 10, background: '#b91c1c' }}
              >
                Annuler mon inscription
              </button>
            </>
          ) : (
            <>
              <p style={{ ...discret, color: '#b91c1c' }}>
                Cette action est définitive.
                {data.payment_status === 'PAID' && ' Un remboursement vous sera effectué.'}
              </p>
              <button
                type="button"
                disabled={occupe}
                onClick={annuler}
                style={{ marginTop: 10, background: '#b91c1c' }}
              >
                Oui, annuler définitivement
              </button>
              <button
                type="button"
                onClick={() => setConfirmer(false)}
                style={{ marginTop: 10, background: '#6b7280' }}
              >
                Non, garder mon inscription
              </button>
            </>
          )}
        </section>
      )}

      {erreur && (
        <p role="alert" style={{ color: '#b91c1c' }}>
          {erreur}
        </p>
      )}
    </>
  )
}