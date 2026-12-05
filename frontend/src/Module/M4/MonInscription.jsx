import { useCallback, useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import './Inscription.css'
import GererInscription from './GererInscription'
import LienEnLigne from './LienEnLigne'
import PaiementCarte from './PaiementCarte'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i

const STATUTS = {
  PAID: ['paye', 'Payé'],
  PENDING: ['attente', 'En attente de paiement'],
  FAILED: ['echec', 'Paiement échoué'],
}

const formaterPrix = (prix) => (Number(prix) === 0 ? 'Gratuit' : `${prix} DA`)

function MonInscription() {
  const { reference } = useParams()
  const navigate = useNavigate()
  const [saisie, setSaisie] = useState('')
  const [data, setData] = useState(null)
  const [erreur, setErreur] = useState(null)

  const charger = useCallback(() => {
    if (!reference) return
    fetch(`${API}/api/payments/registrations/${reference}/status/`)
      .then(async (r) => ({ ok: r.ok, code: r.status, d: await r.json().catch(() => ({})) }))
      .then(({ ok, code, d }) => {
        if (!ok) {
          setErreur(code === 429 ? 'Trop de requêtes, réessayez plus tard' : 'Inscription introuvable')
          return
        }
        setData(d)
      })
      .catch(() => setErreur('Serveur injoignable'))
  }, [reference])

  useEffect(() => {
    charger()
  }, [charger])

  const chercher = (e) => {
    e.preventDefault()
    const m = saisie.match(UUID)
    if (!m) {
      setErreur('Référence invalide')
      return
    }
    setErreur(null)
    navigate(`/mon-inscription/${m[0]}`)
  }

  if (!data) {
    return (
      <div className="inscription">
        <h2>Mon inscription</h2>
        <form onSubmit={chercher}>
          <label htmlFor="ref">Votre référence (indiquée sur le reçu)</label>
          <input
            id="ref"
            placeholder="Référence d'inscription"
            value={saisie}
            onChange={(e) => setSaisie(e.target.value)}
          />
          <button type="submit" style={{ marginTop: 8 }}>Retrouver mon inscription</button>
        </form>
        {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}
      </div>
    )
  }

  const [classeStatut, libelleStatut] = data.cancelled
    ? ['echec', 'Inscription annulée']
    : STATUTS[data.payment_status] || ['attente', data.payment_status]
  const finEvenement = data.event_end
    ? new Date(data.event_end).toLocaleDateString('fr-FR', {
        day: 'numeric',
        month: 'long',
        year: 'numeric',
      })
    : null
  const base = `${API}/api/payments/registrations/${data.reference}`

  return (
    <div className="inscription">
      <h2>Mon inscription</h2>
      <p>{data.full_name}, catégorie {data.category} : {formaterPrix(data.amount)}</p>
      <p style={{ margin: 0, color: '#6b7280' }}>
        {data.event} · {data.mode === 'ONLINE' ? 'en ligne' : 'en présentiel'}
      </p>
      <span className={`statut ${classeStatut}`}>{libelleStatut}</span>
      <p className="reference">Référence : {data.reference}</p>

        {data.cancelled && (
        <>
          <p style={{ color: '#6b7280', fontSize: 14 }}>
            Cette inscription a été annulée. Vous pouvez vous inscrire de nouveau si des
            places sont disponibles.
          </p>
          {data.refund_amount && (
            <p style={{ color: '#166534', fontSize: 14, fontWeight: 600 }}>
              Remboursement de {data.refund_amount} DA : il sera effectué par l'organisation.
            </p>
          )}
        </>
      )}

      {!data.cancelled && data.payment_status !== 'PAID' && (
        <PaiementCarte reference={data.reference} montant={data.amount} onPaid={charger} />
      )}

      {data.receipt_available && (
        <a className="lien-recu" href={`${base}/receipt/`} target="_blank" rel="noreferrer">
          Télécharger le reçu (PDF)
        </a>
      )}
      {data.badge_available && (
        <a
          className="lien-recu"
          style={{ background: '#1f3a5f' }}
          href={`${base}/badge/`}
          target="_blank"
          rel="noreferrer"
        >
          Télécharger le badge (PDF)
        </a>
      )}

      {data.payment_status === 'PAID' && data.personal_token && (
        <LienEnLigne jeton={data.personal_token} />
      )}

      {data.badge_available &&
        (data.certificate_available ? (
          <a
            className="lien-recu"
            style={{ background: '#b8860b' }}
            href={`${base}/certificate/`}
            target="_blank"
            rel="noreferrer"
          >
            Télécharger l'attestation (PDF)
          </a>
        ) : (
          <>
            <a
              className="lien-recu"
              aria-disabled="true"
              onClick={(e) => e.preventDefault()}
              style={{ background: '#d1d5db', color: '#6b7280', cursor: 'not-allowed' }}
            >
              Attestation (PDF)
            </a>
            <p style={{ fontSize: 13, color: '#6b7280', margin: '4px 0 0' }}>
              {data.present
                ? finEvenement
                  ? `Disponible à partir du ${finEvenement}.`
                  : "Disponible après l'événement."
                : "Disponible après l'événement, pour les participants présents."}
            </p>
          </>
        ))}

      {!data.cancelled && <GererInscription data={data} onChange={charger} />}

      <button
        type="button"
        onClick={() => {
          setData(null)
          setErreur(null)
          navigate('/mon-inscription')
        }}
        style={{ marginTop: 16, background: '#6b7280' }}
      >
        Chercher une autre inscription
      </button>
    </div>
  )
}

export default MonInscription