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

function Hebergements({ base }) {
  const [liste, setListe] = useState([])
  const [form, setForm] = useState({ name: '', places: '', description: '' })
  const [erreur, setErreur] = useState('')

  const charger = useCallback(async () => {
    const r = await fetch(`${base}/hebergements/`, { credentials: 'include' })
    if (r.ok) setListe(await r.json())
  }, [base])

  useEffect(() => {
    const t = setTimeout(charger, 0)
    return () => clearTimeout(t)
  }, [charger])

  async function ajouter(e) {
    e.preventDefault()
    setErreur('')
    const r = await fetch(`${base}/hebergements/`, {
      method: 'POST',
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': await csrfToken() },
      body: JSON.stringify({ ...form, places: Number(form.places) }),
    })
    const body = await r.json().catch(() => ({}))
    if (!r.ok) return setErreur(body.detail || 'Ajout impossible')
    setForm({ name: '', places: '', description: '' })
    charger()
  }

  async function supprimer(id) {
    setErreur('')
    const r = await fetch(`${base}/hebergements/${id}/`, {
      method: 'DELETE',
      credentials: 'include',
      headers: { 'X-CSRFToken': await csrfToken() },
    })
    if (!r.ok) {
      const body = await r.json().catch(() => ({}))
      return setErreur(body.detail || 'Suppression impossible')
    }
    charger()
  }

  return (
    <>
      <h2>Hébergement (résidence universitaire)</h2>
      {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}
      {liste.map((h) => (
        <article className="tb-panel" key={h.id} style={{ padding: 16, marginTop: 12 }}>
          <h3>{h.name}</h3>
          <p>{h.description}</p>
          <p>{h.booked} réservée(s) sur {h.places} place(s).</p>
          <button type="button" onClick={() => supprimer(h.id)}>Supprimer</button>
        </article>
      ))}
      <form className="tb-panel" onSubmit={ajouter} style={{ padding: 16, marginTop: 12, display: 'grid', gap: 8 }}>
        <input required placeholder="Nom (ex. Cité universitaire A)" value={form.name}
          onChange={(e) => setForm({ ...form, name: e.target.value })} />
        <input placeholder="Description" value={form.description}
          onChange={(e) => setForm({ ...form, description: e.target.value })} />
        <input required type="number" min="1" placeholder="Nombre de places" value={form.places}
          onChange={(e) => setForm({ ...form, places: e.target.value })} />
        <button type="submit" className="tb-btn-primary">Ajouter un hébergement</button>
      </form>
      <p><a className="tb-btn" href={`${base}/hebergements.csv`}>Liste des hébergés (CSV)</a></p>
    </>
  )
}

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
      <h1>Éditions</h1>
      <p>Documents de la manifestation, dépôt des actes et hébergement.</p>
      {error && <p role="alert" style={{ color: '#b91c1c' }}>{error}</p>}

      <h2>Avant et pendant l&apos;événement</h2>
      <div className="tb-links">
        {data?.slug && (
          <>
            <a className="tb-btn" href={`${API}/programs/public/${data.slug}/programme.pdf`}>Programme</a>
            <a className="tb-btn" href={`${API}/programs/public/${data.slug}/resumes.pdf`}>Livre des résumés</a>
          </>
        )}
        <a className="tb-btn" href={`${API}/programs/events/${id}/participants.pdf`}>Liste des participants (PDF)</a>
        <a className="tb-btn" href={`${API}/payments/ats/events/${id}/export/`}>Liste des participants (CSV)</a>
        <a className="tb-btn" href={`${API}/programs/events/${id}/emargement.pdf`}>Feuille d&apos;émargement</a>
      </div>

      <h2>Après l&apos;événement</h2>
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
      <Hebergements base={base} />
      <p style={{ marginTop: 16 }}><Link to="/tableaux-de-bord">← Retour aux tableaux de bord</Link></p>
    </section>
  )
}
