import { useCallback, useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import '../../modules/dashboards/dashboards.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'

function csrfCookie() {
  const found = document.cookie.split('; ').find((c) => c.startsWith('csrftoken='))
  return found ? decodeURIComponent(found.substring('csrftoken='.length)) : ''
}

async function csrfToken() {
  if (csrfCookie()) return csrfCookie()
  await fetch(`${API}/m1/auth/csrf/`, { credentials: 'include', cache: 'no-store' })
  return csrfCookie()
}

const CIBLES = [
  ['BIB', 'Archivage BIB', "Dépôt des actes à la bibliothèque (service simulé)."],
  ['ASJP', 'Indexation ASJP', "Indexation sur la plateforme nationale de revues (service simulé, après la BIB)."],
]

export default function Archivage() {
  const { id } = useParams()
  const base = `${API}/payments/events/${id}`
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState('')

  const load = useCallback(async () => {
    try {
      const r = await fetch(`${base}/depots/`, { credentials: 'include' })
      const body = await r.json()
      if (!r.ok) throw new Error(body.detail || `Erreur ${r.status}`)
      setData(body)
    } catch (e) {
      setError(e.message)
    }
  }, [base])

  useEffect(() => {
    const t = setTimeout(load, 0)
    return () => clearTimeout(t)
  }, [load])

  async function deposer(target) {
    setBusy(target)
    setError('')
    try {
      const r = await fetch(`${base}/depots/`, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': await csrfToken() },
        body: JSON.stringify({ target }),
      })
      const body = await r.json()
      if (!r.ok) throw new Error(body.detail || `Erreur ${r.status}`)
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy('')
    }
  }

  const faits = Object.fromEntries((data?.deposits || []).map((d) => [d.target, d]))

  return (
    <section className="tb-page">
      <h1>Clôture et archivage</h1>
      <p>Documents de fin de manifestation et dépôt des actes.</p>
      {error && <p role="alert" style={{ color: '#b91c1c' }}>{error}</p>}

      <h2>Documents</h2>
      <div className="tb-links">
        <a className="tb-btn" href={`${base}/rapport-final.pdf`}>Rapport final</a>
        <a className="tb-btn" href={`${base}/livre-actes.pdf`}>Livre d&apos;actes</a>
        <a className="tb-btn" href={`${base}/archive.zip`}>Archive complète (ZIP)</a>
      </div>

      <h2>Dépôt des actes</h2>
      <p>{data ? `${data.communications} communication(s) retenue(s).` : 'Chargement…'}</p>
      <div className="tb-panels">
        {CIBLES.map(([cible, titre, texte]) => {
          const d = faits[cible]
          return (
            <article className="tb-panel" key={cible} style={{ padding: 16, marginTop: 12 }}>
              <h3>{titre}</h3>
              <p>{texte}</p>
              {d ? (
                <>
                  <p><strong>Référence :</strong> {d.reference}</p>
                  {d.doi && <p><strong>DOI :</strong> {d.doi}</p>}
                  <p>Déposé le {new Date(d.deposited_at).toLocaleString('fr-FR')} — {d.items} communication(s).</p>
                </>
              ) : (
                <button type="button" className="tb-btn-primary" disabled={!!busy || !data}
                  onClick={() => deposer(cible)}>
                  {busy === cible ? 'Dépôt…' : 'Déposer'}
                </button>
              )}
            </article>
          )
        })}
      </div>
      <p style={{ marginTop: 16 }}><Link to="/dashboards">← Retour aux tableaux de bord</Link></p>
    </section>
  )
}
