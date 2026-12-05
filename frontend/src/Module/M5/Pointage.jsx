import { useState, useEffect } from 'react'
import { Html5Qrcode } from 'html5-qrcode'
import ListeInscrits from './ListeInscrits'
import '../M4/Inscription.css'
import './Pointage.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i
const CLE = 'ats_token'
const CLE_NOM = 'ats_user'

function lire(cle) {
  try {
    return sessionStorage.getItem(cle) || ''
  } catch {
    return ''
  }
}

function garder(cle, valeur) {
  try {
    if (valeur) sessionStorage.setItem(cle, valeur)
    else sessionStorage.removeItem(cle)
  } catch {
    /* stockage indisponible : la session durera le temps de la page */
  }
}

function vibrer(motif) {
  try {
    navigator.vibrate?.(motif)
  } catch {
    /* appareil sans vibration */
  }
}

const heure = (iso) =>
  new Date(iso).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })

function Pointage() {
  const [token, setToken] = useState(() => lire(CLE))
  const [nomAgent, setNomAgent] = useState(() => lire(CLE_NOM))
  const [utilisateur, setUtilisateur] = useState('')
  const [motDePasse, setMotDePasse] = useState('')
  const [reference, setReference] = useState('')
  const [resultat, setResultat] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [camera, setCamera] = useState(false)
  const [onglet, setOnglet] = useState('pointage')
  const [envoi, setEnvoi] = useState(false)
  const [pointes, setPointes] = useState(0)

  const deconnexion = () => {
    garder(CLE, '')
    garder(CLE_NOM, '')
    setToken('')
    setNomAgent('')
    setCamera(false)
    setResultat(null)
    setPointes(0)
    setOnglet('pointage')
  }

  const changerOnglet = (nom) => {
    setCamera(false)
    setOnglet(nom)
  }

  const connexion = async (e) => {
    e.preventDefault()
    setErreur(null)
    setEnvoi(true)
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
      garder(CLE, data.token)
      garder(CLE_NOM, data.username || utilisateur)
      setToken(data.token)
      setNomAgent(data.username || utilisateur)
      setMotDePasse('')
    } catch {
      setErreur('Serveur injoignable')
    } finally {
      setEnvoi(false)
    }
  }

  const refuser = (message) => {
    setResultat({ type: 'refus', message })
    vibrer([200, 100, 200])
  }

  const pointer = async (texte) => {
    setErreur(null)
    setResultat(null)
    const m = String(texte).match(UUID)
    if (!m) {
      refuser('Référence invalide')
      return
    }
    setEnvoi(true)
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
        refuser(data.error || 'Inscription introuvable')
        return
      }
      setResultat({ type: data.already_checked_in ? 'deja' : 'ok', ...data })
      if (!data.already_checked_in) setPointes((n) => n + 1)
      setReference('')
      vibrer(data.already_checked_in ? [120, 80, 120] : 120)
    } catch {
      refuser('Serveur injoignable')
    } finally {
      setEnvoi(false)
    }
  }

  const scannerLeSuivant = () => {
    setResultat(null)
    setErreur(null)
    setCamera(true)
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
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [camera])

  if (!token) {
    return (
      <main className="pt-page">
        <div className="pt-connexion">
          <div className="pt-logo" aria-hidden="true">✓</div>
          <h1>Espace accueil</h1>
          <p className="pt-sous">Personnel ATS et bénévoles : connectez-vous pour pointer les participants.</p>
          <form onSubmit={connexion}>
            <label htmlFor="utilisateur">Identifiant</label>
            <input
              id="utilisateur"
              autoComplete="username"
              required
              value={utilisateur}
              onChange={(e) => setUtilisateur(e.target.value)}
            />
            <label htmlFor="mdp">Mot de passe</label>
            <input
              id="mdp"
              type="password"
              autoComplete="current-password"
              required
              value={motDePasse}
              onChange={(e) => setMotDePasse(e.target.value)}
            />
            {erreur && <p role="alert" className="pt-erreur">{erreur}</p>}
            <button type="submit" className="pt-bouton" disabled={envoi}>
              {envoi ? 'Connexion…' : 'Se connecter'}
            </button>
          </form>
        </div>
      </main>
    )
  }

  return (
    <main className="pt-page">
      <header className="pt-entete">
        <div>
          <p className="pt-surtitre">Espace accueil</p>
          <p className="pt-agent">{nomAgent || 'Agent'}</p>
        </div>
        <button type="button" className="pt-bouton-discret" onClick={deconnexion}>
          Se déconnecter
        </button>
      </header>

      <div className="pt-onglets" role="tablist" aria-label="Sections">
        <button
          type="button"
          role="tab"
          aria-selected={onglet === 'pointage'}
          className={onglet === 'pointage' ? 'actif' : ''}
          onClick={() => changerOnglet('pointage')}
        >
          Pointage
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={onglet === 'inscrits'}
          className={onglet === 'inscrits' ? 'actif' : ''}
          onClick={() => changerOnglet('inscrits')}
        >
          Inscrits
        </button>
      </div>

      {onglet === 'pointage' && (
        <>
          <section className="pt-carte" aria-label="Scanner un badge">
            <div className="pt-compteur" aria-live="polite">
              <strong>{pointes}</strong>
              <span>pointé{pointes > 1 ? 's' : ''} sur cet appareil</span>
            </div>

            <button
              type="button"
              className={`pt-bouton ${camera ? 'secondaire' : ''}`}
              onClick={() => setCamera(!camera)}
              disabled={envoi}
            >
              {camera ? 'Arrêter la caméra' : 'Scanner le badge avec la caméra'}
            </button>

            {camera && <div id="lecteur" className="pt-lecteur" />}

            <form
              onSubmit={(e) => {
                e.preventDefault()
                pointer(reference)
              }}
            >
              <label htmlFor="ref">Ou saisir la référence</label>
              <div className="pt-saisie">
                <input
                  id="ref"
                  placeholder="Référence"
                  autoComplete="off"
                  value={reference}
                  onChange={(e) => setReference(e.target.value)}
                />
                <button type="submit" className="pt-bouton" disabled={envoi || !reference.trim()}>
                  Pointer
                </button>
              </div>
            </form>

            {erreur && <p role="alert" className="pt-erreur">{erreur}</p>}
          </section>

          <div aria-live="assertive">
            {resultat && (
              <section className={`pt-resultat ${resultat.type}`}>
                <div className="pt-icone" aria-hidden="true">
                  {resultat.type === 'ok' ? '✓' : resultat.type === 'deja' ? '!' : '✕'}
                </div>
                <p className="pt-statut">
                  {resultat.type === 'ok' && 'Présence enregistrée'}
                  {resultat.type === 'deja' && 'Déjà pointé'}
                  {resultat.type === 'refus' && 'Accès refusé'}
                </p>

                {resultat.type === 'refus' ? (
                  <p className="pt-message">{resultat.message}</p>
                ) : (
                  <>
                    <p className="pt-nom">{resultat.full_name}</p>
                    <p className="pt-categorie">{resultat.category}</p>
                    <p className="pt-paiement">
                      {resultat.payment_status === 'PAID'
                        ? '✓ Paiement confirmé'
                        : 'Paiement non confirmé'}
                    </p>
                    {resultat.type === 'deja' && resultat.checked_at && (
                      <p className="pt-heure">Premier pointage à {heure(resultat.checked_at)}</p>
                    )}
                  </>
                )}

                <button type="button" className="pt-suivant" onClick={scannerLeSuivant}>
                  Scanner le suivant
                </button>
              </section>
            )}
          </div>
        </>
      )}

      {onglet === 'inscrits' && (
        <div className="inscription pt-inscrits">
          <ListeInscrits
            token={token}
            onExpire={() => {
              deconnexion()
              setErreur('Session expirée : reconnecte-toi')
            }}
          />
        </div>
      )}
    </main>
  )
}

export default Pointage
