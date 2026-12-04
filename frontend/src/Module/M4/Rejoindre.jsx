import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { Medaille, Croix } from '../M5/Verification'
import '../M5/Verification.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'

const MESSAGES = {
  404: "Ce lien n'est pas valide.",
  400: "Cette inscription est en présentiel : ce lien ne la concerne pas.",
  402: "Le paiement de votre inscription n'est pas encore confirmé.",
  429: 'Trop de tentatives, réessayez dans une minute.',
}

export default function Rejoindre() {
  const { token } = useParams()
  const [etat, setEtat] = useState('pret')
  const [data, setData] = useState(null)
  const [erreur, setErreur] = useState('')

  async function rejoindre() {
    setEtat('envoi')
    try {
      const r = await fetch(`${API}/api/payments/join/${token}/`, { method: 'POST' })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) {
        setErreur(MESSAGES[r.status] || 'Une erreur est survenue.')
        setEtat('erreur')
        return
      }
      setData(d)
      setEtat('ok')
    } catch {
      setErreur('Serveur injoignable, réessayez.')
      setEtat('erreur')
    }
  }

  const ok = etat === 'ok'
  const echec = etat === 'erreur'

  return (
    <div className="verif">
      <div className={`verif-cadre ${echec ? 'invalide' : ''}`}>
        <span className="coin hg" /><span className="coin hd" />
        <span className="coin bg" /><span className="coin bd" />

        {(etat === 'pret' || etat === 'envoi') && (
          <>
            <h2 className="verif-titre">Participation<br />en ligne</h2>
            <p className="verif-sous">
              Cliquez sur le bouton pour confirmer votre présence à l'événement.
            </p>
            <button
              type="button"
              onClick={rejoindre}
              disabled={etat === 'envoi'}
              style={{
                width: '100%', padding: '14px', border: 0, borderRadius: 10,
                background: '#1a6103', color: '#fff', fontSize: 16,
                fontWeight: 700, cursor: 'pointer', marginTop: 8,
              }}
            >
              {etat === 'envoi' ? 'Connexion…' : "Rejoindre l'événement"}
            </button>
          </>
        )}

        {ok && (
          <>
            <h2 className="verif-titre">
              {data.already_joined ? <>Déjà<br />connecté</> : <>Présence<br />confirmée</>}
            </h2>
            <p className="verif-sous">Votre connexion a bien été enregistrée.</p>
            <div className="verif-champ"><span>Participant :</span><p>{data.full_name}</p></div>
            <div className="verif-champ"><span>Événement :</span><p>{data.event}</p></div>
            <div className="verif-sceau"><Medaille /></div>
          </>
        )}

        {echec && (
          <>
            <h2 className="verif-titre">Accès<br />impossible</h2>
            <p className="verif-sous">{erreur}</p>
            <div className="verif-sceau"><Croix /></div>
          </>
        )}
      </div>
    </div>
  )
}