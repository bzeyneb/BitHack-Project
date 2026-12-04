import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Medaille, Croix } from './Verification'
import './Verification.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'

export default function VerificationInscription() {
  const { reference } = useParams()
  const [data, setData] = useState(null)
  const [etat, setEtat] = useState('chargement')

  useEffect(() => {
    fetch(`${API}/api/payments/registrations/${reference}/verify/`)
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

        <div className="verif-sceau">
          <p className="verif-pied">Vérification effectuée<br />par le serveur</p>
          {ok ? <Medaille /> : <Croix />}
        </div>
      </div>
    </div>
  )
}