
import {
  useState,
  useEffect,
  useRef,
  useCallback,
} from 'react'

import { Html5Qrcode } from 'html5-qrcode'
import '../M4/Inscription.css'
import ListeInscrits from './ListeInscrits'

const API = (
  import.meta.env.VITE_API_BASE_URL || '/api'
).replace(/\/+$/, '')

const UUID =
  /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i

function getCsrfToken() {
  const cookie = document.cookie
    .split(';')
    .map((item) => item.trim())
    .find((item) => item.startsWith('csrftoken='))

  return cookie
    ? decodeURIComponent(
        cookie.substring('csrftoken='.length)
      )
    : ''
}

async function ensureCsrfToken() {
  const existingToken = getCsrfToken()

  if (existingToken) {
    return existingToken
  }

  const response = await fetch(
    `${API}/m1/auth/csrf/`,
    {
      method: 'GET',
      credentials: 'include',
      cache: 'no-store',
    }
  )

  if (!response.ok) {
    throw new Error(
      'Impossible de sécuriser la requête.'
    )
  }

  const token = getCsrfToken()

  if (!token) {
    throw new Error(
      'Jeton CSRF indisponible. Reconnectez-vous.'
    )
  }

  return token
}

function Pointage() {
  const [onglet, setOnglet] = useState('pointage')
  const [reference, setReference] = useState('')
  const [resultat, setResultat] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [camera, setCamera] = useState(false)
  const [loading, setLoading] = useState(false)

  const requestLock = useRef(false)

  const pointer = useCallback(async (texte) => {
    if (requestLock.current) return

    setErreur(null)
    setResultat(null)

    const match = String(texte).match(UUID)

    if (!match) {
      setErreur('Référence invalide.')
      return
    }

    requestLock.current = true
    setLoading(true)
    setCamera(false)

    try {
      const csrfToken = await ensureCsrfToken()

      const response = await fetch(
        `${API}/payments/registrations/${match[0]}/check-in/`,
        {
          method: 'POST',
          credentials: 'include',

          headers: {
            Accept: 'application/json',
            'X-CSRFToken': csrfToken,
          },
        }
      )

      const data = await response
        .json()
        .catch(() => ({}))

      if (!response.ok) {
        const message =
          data.error || data.detail

        if (response.status === 401) {
          setErreur(
            'Session expirée. Veuillez vous reconnecter.'
          )
        } else if (response.status === 403) {
          setErreur(
            message ||
            'Accès refusé : vérifiez votre session et vos permissions ATS.'
          )
        } else if (response.status === 404) {
          setErreur(
            'Inscription introuvable.'
          )
        } else if (response.status === 400) {
          setErreur(
            message ||
            'Cette inscription ne peut pas être pointée.'
          )
        } else {
          setErreur(
            message ||
            `Erreur serveur (${response.status}).`
          )
        }

        return
      }

      setResultat(data)

    } catch (error) {
      setErreur(
        error instanceof TypeError
          ? 'Serveur injoignable.'
          : error.message ||
            'Une erreur est survenue.'
      )

    } finally {
      requestLock.current = false
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!camera) return

    let active = true
    let scanned = false
    let started = false

    const scanner = new Html5Qrcode('lecteur')

    const demarrage = scanner
      .start(
        { facingMode: 'environment' },

        {
          fps: 10,
          qrbox: 220,
        },

        (texte) => {
          if (!active || scanned) return

          scanned = true

          setCamera(false)
          pointer(texte)
        },

        () => {}
      )
      .then(() => {
        started = true
      })
      .catch(() => {
        if (active) {
          setErreur(
            'Caméra indisponible : saisissez la référence à la main.'
          )

          setCamera(false)
        }
      })

    return () => {
      active = false

      demarrage
        .then(async () => {
          if (started) {
            await scanner.stop()
          }

          scanner.clear()
        })
        .catch(() => {})
    }
  }, [camera, pointer])

  return (
    <div className="inscription">

      <h2>Espace ATS</h2>
      <div style={{ display: 'flex', gap: 8, marginBottom: 12 }}>
        {['pointage', 'inscrits'].map((nom) => (
          <button key={nom} type="button" disabled={loading}
            aria-pressed={onglet === nom}
            onClick={() => { setCamera(false); setOnglet(nom) }}
            style={{ background: onglet === nom ? '#2563eb' : '#6b7280' }}>
            {nom === 'pointage' ? 'Pointage' : 'Inscrits'}
          </button>
        ))}
      </div>
      {onglet === 'pointage' ? (<>

      <button
        type="button"
        disabled={loading}
        onClick={() =>
          setCamera((previous) => !previous)
        }
        style={{
          background: camera
            ? '#6b7280'
            : '#2563eb',

          opacity: loading ? 0.6 : 1,
        }}
      >
        {camera
          ? 'Arrêter la caméra'
          : 'Scanner le badge avec la caméra'}
      </button>

      {camera && (
        <div
          id="lecteur"
          style={{ marginTop: 12 }}
        />
      )}

      <form
        onSubmit={(event) => {
          event.preventDefault()
          pointer(reference)
        }}
      >
        <label htmlFor="ref">
          Ou saisir la référence
        </label>

        <input
          id="ref"
          placeholder="Référence du participant"
          value={reference}
          disabled={loading}
          onChange={(event) =>
            setReference(event.target.value)
          }
          autoComplete="off"
          required
        />

        <button
          type="submit"
          disabled={loading}
          style={{
            marginTop: 8,
            opacity: loading ? 0.6 : 1,
            cursor: loading ? 'wait' : 'pointer',
          }}
        >
          {loading
            ? 'Vérification en cours...'
            : 'Pointer'}
        </button>

      </form>

      {loading && (
        <p
          role="status"
          style={{
            color: '#64748b',
            textAlign: 'center',
          }}
        >
          Vérification de l'inscription
          et du paiement...
        </p>
      )}

      {erreur && (
        <p
          role="alert"
          style={{
            color: '#b91c1c',
            overflowWrap: 'anywhere',
          }}
        >
          {erreur}
        </p>
      )}

      {resultat && (
        <div
          role="status"
          style={{
            marginTop: 16,
            padding: 16,
            borderRadius: 12,
            textAlign: 'center',

            background:
              resultat.already_checked_in
                ? '#fef3c7'
                : '#dcfce7',

            color:
              resultat.already_checked_in
                ? '#92400e'
                : '#166534',
          }}
        >
          <p
            style={{
              margin: 0,
              fontWeight: 600,
            }}
          >
            {resultat.already_checked_in
              ? 'DÉJÀ POINTÉ'
              : 'PRÉSENCE ENREGISTRÉE'}
          </p>

          <p
            style={{
              margin: '8px 0 0',
              fontSize: 28,
              fontWeight: 700,
            }}
          >
            {resultat.full_name}
          </p>

          <p
            style={{
              margin: 0,
              fontSize: 18,
            }}
          >
            {resultat.category}
          </p>

          {resultat.checked_at && (
            <p
              style={{
                marginTop: 8,
                fontSize: 12,
              }}
            >
              Pointage :{' '}
              {new Date(
                resultat.checked_at
              ).toLocaleString('fr-FR')}
            </p>
          )}

        </div>
      )}

      </>) : <ListeInscrits />}
    </div>
  )
}

export default Pointage
