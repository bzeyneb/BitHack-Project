import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Coche, Croix } from './Verification'
import './Verification.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'
const COULEURS = {
  PARTICIPATION: '#14396b',
  PRESENTER: '#7a1f2e',
  EVALUATOR: '#3a424d',
  ORGANIZER: '#165c37',
  VOLUNTEER: '#a06a00',
}

export default function VerificationAttestation() {
  const { code } = useParams()
  const [data, setData] = useState(null)
  const [etat, setEtat] = useState('chargement')

  useEffect(() => {
    fetch(`${API}/api/payments/attestations/${code}/verify/`)
      .then(async (r) => ({ ok: r.ok, d: await r.json().catch(() => ({})) }))
      .then(({ ok, d }) => {
        if (!ok) {
          setEtat('introuvable')
          return
        }
        setData(d)
        setEtat(d.valid ? 'valide' : 'revoquee')
      })
      .catch(() => setEtat('introuvable'))
  }, [code])

  if (etat === 'chargement') {
    return <div className="verif"><p className="verif-sous">Vérification…</p></div>
  }

  const ok = etat === 'valide'
  const titres = {
    valide: <>Attestation<br />authentique</>,
    revoquee: <>Attestation<br />révoquée</>,
    introuvable: <>Attestation<br />introuvable</>,
  }
  const sousTitres = {
    valide: 'Cette attestation a bien été délivrée.',
    revoquee: "Cette attestation a été révoquée : elle n'est plus valable.",
    introuvable: 'Aucune attestation ne correspond à ce code.',
  }

  return (
    <div className="verif">
      <div
        className={`verif-cadre ${ok ? '' : 'invalide'}`}
        style={ok && data ? { '--accent': COULEURS[data.kind] } : undefined}
>
        <span className="coin hg" /><span className="coin hd" />
        <span className="coin bg" /><span className="coin bd" />
        <h2 className="verif-titre">{titres[etat]}</h2>
        <p className="verif-sous">{sousTitres[etat]}</p>

        {etat !== 'introuvable' && data && (
          <>
            <div className="verif-champ"><span>Titulaire :</span><p>{data.full_name}</p></div>
            <div className="verif-champ"><span>Type :</span><p>{data.kind_label}{data.role ? ` - ${data.role}` : ''}</p></div>
            <div className="verif-champ"><span>Événement :</span><p>{data.event}</p></div>
          </>
        )}

        <div className="verif-sceau">
          <p className="verif-pied">Vérification effectuée<br />par le serveur</p>
          {ok ? <Coche /> : <Croix />}
        </div>
      </div>
    </div>
  )
}
