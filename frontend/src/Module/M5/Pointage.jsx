import { useState, useEffect } from 'react'
import { Html5Qrcode } from 'html5-qrcode'
import '../M4/Inscription.css'

const API = import.meta.env.VITE_API_URL || 'https://bithack-backend-o6py.onrender.com'
const UUID = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/i

function Pointage() {
  const [reference, setReference] = useState('')
  const [resultat, setResultat] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [camera, setCamera] = useState(false)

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
      })
      const data = await r.json()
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

  return (
    <div className="inscription">
      <h2>Pointage à l'entrée</h2>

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
        </div>
      )}
    </div>
  )
}

export default Pointage