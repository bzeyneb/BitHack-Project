import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Medaille, Croix } from './Verification'
import './Verification.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'

export default function VerificationInscription() {
  const { reference } = useParams()
  const [data, setData] = useState(null)
  const [etat, setEtat] = useState('chargement')
  const [erreurPaiement, setErreurPaiement] = useState('')

  useEffect(() => {
    fetch(`${API}/payments/registrations/${reference}/verify/`)
      .then(async (r) => ({ ok: r.ok, d: await r.json().catch(() => ({})) }))
      .then(({ ok, d }) => {
        if (!ok) {
          setEtat('introuvable')
          return
        }
        setData(d)
        setEtat(d.valid ? 'valide' : 'attente')
      })
      .catch(() => setEtat('introuvable'))
  }, [reference])

  const payer = async () => {
    setErreurPaiement('')
    try {
      const r = await fetch(`${API}/payments/registrations/${reference}/checkout/`, { method: 'POST' })
      const d = await r.json()
      if (!r.ok) throw new Error(d.error)
      window.location.assign(d.payment_url)
    } catch (e) {
      setErreurPaiement(e.message || 'Passerelle indisponible')
    }
  }

  if (etat === 'chargement') {
    return <div className="verif"><p className="verif-sous">Vérification…</p></div>
  }

  const ok = etat === 'valide'
  const titres = {
    valide: <>Inscription<br />confirmée</>,
    attente: <>Paiement<br />en attente</>,
    introuvable: <>Inscription<br />introuvable</>,
  }
  const sousTitres = {
    valide: 'Le paiement de cette inscription a bien été reçu.',
    attente: "Cette inscription n'est pas encore payée.",
    introuvable: 'Aucune inscription ne correspond à ce code.',
  }

  return (
    <div className="verif">
      <div className={`verif-cadre ${ok ? '' : 'invalide'}`}>
        <span className="coin hg" /><span className="coin hd" />
        <span className="coin bg" /><span className="coin bd" />
        <h2 className="verif-titre">{titres[etat]}</h2>
        <p className="verif-sous">{sousTitres[etat]}</p>

        {etat !== 'introuvable' && data && (
          <>
            <div className="verif-champ"><span>Participant :</span><p>{data.full_name}</p></div>
            <div className="verif-champ"><span>Catégorie :</span><p>{data.category}</p></div>
            <div className="verif-champ"><span>Événement :</span><p>{data.event}</p></div>
          </>
        )}

        {etat === 'attente' && (
          <p>
            <button type="button" onClick={payer} style={{ background: '#151e42', color: '#fff', border: 0, borderRadius: 8, padding: '10px 18px', cursor: 'pointer' }}>Payer par carte CIB (SATIM simulée)</button>
            {erreurPaiement && <span role="alert"> {erreurPaiement}</span>}
          </p>
        )}

        <div className="verif-sceau">
          <p className="verif-pied">Vérification effectuée<br />par le serveur</p>
          {ok ? <Medaille /> : <Croix />}
        </div>
      </div>
    </div>
  )
}