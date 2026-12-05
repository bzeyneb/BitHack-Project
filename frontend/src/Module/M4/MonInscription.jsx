import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import './Inscription.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'

const STATUTS = {
  PAID: ['paye', 'Payé'],
  PENDING: ['attente', 'En attente de paiement'],
  FAILED: ['echec', 'Paiement non abouti'],
}

const formaterDate = (iso) =>
  iso ? new Date(iso).toLocaleDateString('fr-FR', { dateStyle: 'long' }) : ''

function Hebergement({ reference }) {
  const url = `${API}/payments/registrations/${reference}/lodging/`
  const [h, setH] = useState(null)
  const [erreur, setErreur] = useState(null)

  const appel = useCallback(
    async (options) => {
      try {
        const r = await fetch(url, options)
        const d = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(d.error || 'Hébergement indisponible')
        setH(d)
        setErreur(null)
      } catch (e) {
        setErreur(e.message)
      }
    },
    [url]
  )

  useEffect(() => {
    const t = setTimeout(() => appel({}), 0)
    return () => clearTimeout(t)
  }, [appel])

  if (!h || !h.options.length) return null

  const reserver = (id) =>
    appel({
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ lodging_id: id }),
    })

  return (
    <div style={{ marginTop: 16 }}>
      <h3>Hébergement en résidence universitaire</h3>
      {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}
      {h.booking && <p>Réservé : <strong>{h.booking.name}</strong></p>}
      {h.options.map((o) => (
        <p key={o.id}>
          <strong>{o.name}</strong> {o.description && `— ${o.description}`}
          <br />
          {o.available} place(s) disponible(s) sur {o.places}
          <br />
          {h.booking?.lodging_id === o.id ? (
            <button type="button" className="btn-secondaire" onClick={() => appel({ method: 'DELETE' })}>
              Annuler cette réservation
            </button>
          ) : (
            <button type="button" disabled={!o.available} onClick={() => reserver(o.id)}>
              {h.booking ? 'Changer pour cet hébergement' : 'Réserver'}
            </button>
          )}
        </p>
      ))}
    </div>
  )
}

function MonInscription() {
  const { reference } = useParams()
  const navigate = useNavigate()
  const [saisie, setSaisie] = useState('')
  const [data, setData] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [confirmer, setConfirmer] = useState(false)
  const [occupe, setOccupe] = useState(false)

  const charger = useCallback(() => {
    if (!reference) return
    fetch(`${API}/payments/registrations/${reference}/status/`)
      .then(async (r) => {
        const d = await r.json().catch(() => ({}))
        if (!r.ok) throw new Error(d.error || 'Inscription introuvable')
        setData(d)
        setErreur(null)
      })
      .catch((e) => {
        setData(null)
        setErreur(e.message)
      })
  }, [reference])

  useEffect(() => {
    charger()
  }, [charger])

  const chercher = (e) => {
    e.preventDefault()
    const code = saisie.trim()
    if (code) navigate(`/mon-inscription/${code}`)
  }

  const payer = async () => {
    setErreur(null)
    try {
      const r = await fetch(`${API}/payments/registrations/${reference}/checkout/`, {
        method: 'POST',
      })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(d.error || 'Passerelle indisponible')
      window.location.assign(d.payment_url)
    } catch (e) {
      setErreur(e.message)
    }
  }

  const annuler = async () => {
    setErreur(null)
    setOccupe(true)
    try {
      const r = await fetch(`${API}/payments/registrations/${reference}/cancel/`, {
        method: 'POST',
      })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(d.error || "Annulation impossible")
      setConfirmer(false)
      charger()
    } catch (e) {
      setErreur(e.message)
    } finally {
      setOccupe(false)
    }
  }

  if (!reference) {
    return (
      <form className="inscription" onSubmit={chercher}>
        <h2>Retrouver mon inscription</h2>
        <p>Saisissez la référence reçue après votre inscription.</p>
        <label htmlFor="reference">Référence</label>
        <input
          id="reference"
          required
          placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
          value={saisie}
          onChange={(e) => setSaisie(e.target.value)}
        />
        <button type="submit">Retrouver mon inscription</button>
      
      </form>
    )
  }

  if (!data) {
    return (
      <div className="inscription">
        <h2>Mon inscription</h2>
        {erreur ? <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p> : <p>Chargement…</p>}
      </div>
    )
  }

  const base = `${API}/payments/registrations/${data.reference}`
  const finEvenement = data.event_end
    ? new Date(data.event_end).toLocaleDateString('fr-FR', { dateStyle: 'long' })
    : null
  const [classe, libelle] = data.cancelled
    ? ['echec', 'Inscription annulée']
    : STATUTS[data.payment_status] || ['attente', data.payment_status]

  return (
    <div className="inscription">
      <h2>Mon inscription</h2>
      <p>
        <strong>{data.full_name}</strong>
        <br />
        {data.event}
        <br />
        {data.category} · {data.mode === 'ONLINE' ? 'en ligne' : 'en présentiel'} · {data.amount} DA
      </p>
      <p><span className={`statut ${classe}`}>{libelle}</span></p>
      <p className="reference">Référence : {data.reference}</p>

      {data.cancelled && (
        <>
          <p>Annulée le {formaterDate(data.cancelled_at)}.</p>
          {data.refund_amount && (
            <p>
              Remboursement de {data.refund_amount} DA : il sera effectué par l'organisation.
            </p>
          )}
        </>
      )}

      {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

      {!data.cancelled && data.payment_status === 'PAID' && (
        <>
          <a className="lien-recu" href={`${base}/receipt/`} target="_blank" rel="noreferrer">
            Télécharger le reçu (PDF)
          </a>
          <a className="lien-recu" href={`${base}/badge/`} target="_blank" rel="noreferrer">
            Télécharger le badge (PDF)
          </a>
          <a className="lien-recu" href={`${base}/visa-letter/`} target="_blank" rel="noreferrer">
            Lettre d'invitation pour visa (PDF)
          </a>
          {data.certificate_available ? (
            <a className="lien-recu" href={`${base}/certificate/`} target="_blank" rel="noreferrer">
              Télécharger l'attestation (PDF)
            </a>
          ) : (
            <>
              <a
                className="lien-recu"
                aria-disabled="true"
                onClick={(e) => e.preventDefault()}
                style={{ background: '#e2e8f0', color: '#64748b', cursor: 'not-allowed' }}
              >
                Attestation (PDF)
              </a>
              <p style={{ fontSize: 13, color: '#64748b', margin: '4px 0 0' }}>
                {data.present
                  ? finEvenement
                    ? `Disponible à partir du ${finEvenement}.`
                    : "Disponible après l'événement."
                  : "Disponible après l'événement, pour les participants présents."}
              </p>
            </>
          )}
          {data.join_url && (
            <a className="lien-recu" href={data.join_url} target="_blank" rel="noreferrer">
              Rejoindre l'événement
            </a>
          )}
        </>
      )}

      {!data.cancelled && data.payment_status === 'PAID' && data.mode === 'ONSITE' && (
        <Hebergement reference={data.reference} />
      )}

      {!data.cancelled && data.payment_status !== 'PAID' && (
        <p>
          <button type="button" onClick={payer}>
            Payer par carte CIB
          </button>
        </p>
      )}

      {!data.cancelled && (
        <>
          {!data.can_cancel && <p>{data.cancel_blocked_reason}</p>}
          {data.can_cancel && !confirmer && (
            <p>
              <button type="button" className="btn-danger" onClick={() => setConfirmer(true)}>
                Annuler mon inscription
              </button>
            </p>
          )}
          {data.can_cancel && confirmer && (
            <div role="alertdialog" aria-label="Confirmer l'annulation">
              <p>
                Confirmer l'annulation ?
                {data.payment_status === 'PAID' &&
                  ` Un remboursement de ${data.amount} DA vous sera versé par l'organisation.`}
              </p>
              <button type="button" className="btn-danger" disabled={occupe} onClick={annuler}>
                {occupe ? 'Annulation…' : "Oui, annuler l'inscription"}
              </button>
              <button
                type="button"
                className="btn-secondaire"
                style={{ marginTop: 8 }}
                onClick={() => setConfirmer(false)}
              >
                Non, garder mon inscription
              </button>
            </div>
          )}
        </>
      )}
      
    </div>
  )
}

export default MonInscription
