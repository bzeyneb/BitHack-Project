import { useState, useEffect } from 'react'
import { Html5Qrcode } from 'html5-qrcode'
import ListeInscrits from './ListeInscrits'
import '../M4/Inscription.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i
const CLE = 'ats_token'

function lireJeton() {
  try {
    return sessionStorage.getItem(CLE) || ''
  } catch {
    return ''
  }
}

function garderJeton(jeton) {
  try {
    if (jeton) sessionStorage.setItem(CLE, jeton)
    else sessionStorage.removeItem(CLE)
  } catch {
    /* stockage indisponible : la session durera le temps de la page */
  }
}

function Pointage() {
  const [token, setToken] = useState(lireJeton)
  const [utilisateur, setUtilisateur] = useState('')
  const [motDePasse, setMotDePasse] = useState('')
  const [reference, setReference] = useState('')
  const [resultat, setResultat] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [camera, setCamera] = useState(false)
  const [onglet, setOnglet] = useState('pointage')

  const deconnexion = () => {
    garderJeton('')
    setToken('')
    setCamera(false)
    setResultat(null)
    setOnglet('pointage')
  }

  const changerOnglet = (nom) => {
    setCamera(false)
    setOnglet(nom)
  }

  const connexion = async (e) => {
    e.preventDefault()
    setErreur(null)
    try {
      const r = await fetch(`${API}/api/payments/ats/login/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username: utilisateur, password: motDePasse }),
      })
      const data = await r.json()
      if (!r.ok) {
        setErreur(data.error || 'Connexion impossible')
        return
      }
      garderJeton(data.token)
      setToken(data.token)
      setMotDePasse('')
    } catch {
      setErreur('Serveur injoignable')
    }
  }

  const pointer = async (texte) => {
    setErreur(null)
    setResultat(null)
    const m = String(texte).match(UUID)
    if (!m) {
      setErreur('Référence invalide')
      return
    }
    try {
      const r = await fetch(`${API}/api/payments/registrations/${m[0]}/check-in/`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      const data = await r.json()
      if (r.status === 401) {
        deconnexion()
        setErreur('Session expirée : reconnecte-toi')
        return
      }
      if (!r.ok) {
        setErreur(data.error || 'Inscription introuvable')
        return
      }
      setResultat(data)
    } catch {
      setErreur('Serveur injoignable')
    }
  }

  useEffect(() => {
    if (!camera) return
    const scanner = new Html5Qrcode('lecteur')
    const demarrage = scanner
      .start(
        { facingMode: 'environment' },
        { fps: 10, qrbox: 220 },
        (texte) => {
          setCamera(false)
          pointer(texte)
        },
        () => {}
      )
      .catch(() => {
        setErreur('Caméra indisponible : saisis la référence à la main')
        setCamera(false)
      })
    return () => {
      demarrage
        .then(() => scanner.stop())
        .then(() => scanner.clear())
        .catch(() => {})
    }
  }, [camera])

  if (!token) {
    return (
      <div className="inscription">
        <h2>Espace ATS</h2>
        <form onSubmit={connexion}>
          <label htmlFor="utilisateur">Identifiant</label>
          <input
            id="utilisateur"
            autoComplete="username"
            value={utilisateur}
            onChange={(e) => setUtilisateur(e.target.value)}
          />
          <label htmlFor="mdp">Mot de passe</label>
          <input
            id="mdp"
            type="password"
            autoComplete="current-password"
            value={motDePasse}
            onChange={(e) => setMotDePasse(e.target.value)}
          />
          <button type="submit" style={{ marginTop: 8 }}>Se connecter</button>
        </form>
        {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}
      </div>
    )
  }

  return (
    <div className="inscription">
      <h2>Espace ATS</h2>

      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        <button
          type="button"
          onClick={() => changerOnglet('pointage')}
          style={{ background: onglet === 'pointage' ? '#2563eb' : '#6b7280' }}
        >
          Pointage
        </button>
        <button
          type="button"
          onClick={() => changerOnglet('inscrits')}
          style={{ background: onglet === 'inscrits' ? '#2563eb' : '#6b7280' }}
        >
          Inscrits
        </button>
      </div>

      {onglet === 'pointage' && (
        <>
          <button
            type="button"
            onClick={() => setCamera(!camera)}
            style={{ background: camera ? '#6b7280' : '#2563eb' }}
          >
            {camera ? 'Arrêter la caméra' : 'Scanner le badge avec la caméra'}
          </button>

          {camera && <div id="lecteur" style={{ marginTop: 12 }} />}

          <form
            onSubmit={(e) => {
              e.preventDefault()
              pointer(reference)
            }}
          >
            <label htmlFor="ref">Ou saisir la référence</label>
            <input
              id="ref"
              placeholder="Référence du participant"
              value={reference}
              onChange={(e) => setReference(e.target.value)}
            />
            <button type="submit" style={{ marginTop: 8 }}>Pointer</button>
          </form>

          {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

          {resultat && (
            <div
              style={{
                marginTop: 16,
                padding: 16,
                borderRadius: 12,
                textAlign: 'center',
                background: resultat.already_checked_in ? '#fef3c7' : '#dcfce7',
                color: resultat.already_checked_in ? '#92400e' : '#166534',
              }}
            >
              <p style={{ margin: 0, fontWeight: 600 }}>
                {resultat.already_checked_in ? 'DÉJÀ POINTÉ' : 'PRÉSENCE ENREGISTRÉE'}
              </p>
              <p style={{ margin: '8px 0 0', fontSize: 28, fontWeight: 700 }}>
                {resultat.full_name}
              </p>
              <p style={{ margin: 0, fontSize: 18 }}>{resultat.category}</p>
              <p style={{ margin: '8px 0 0', fontSize: 16, fontWeight: 600 }}>
                {resultat.payment_status === 'PAID' ? '✓ Paiement confirmé' : 'Paiement non confirmé'}
              </p>
            </div>
          )}
        </>
      )}

      {onglet === 'inscrits' && (
        <ListeInscrits
          token={token}
          onExpire={() => {
            deconnexion()
            setErreur('Session expirée : reconnecte-toi')
          }}
        />
      )}

      <button
        type="button"
        onClick={deconnexion}
        style={{ marginTop: 16, background: '#6b7280' }}
      >
        Se déconnecter
      </button>
    </div>
  )
}

export default Pointage