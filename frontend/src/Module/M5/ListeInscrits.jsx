import { useState, useEffect } from 'react'

const API = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')
const STATUTS = { PAID: 'Payé', PENDING: 'En attente', FAILED: 'Échec' }

async function appeler(chemin, signal) {
  const r = await fetch(`${API}${chemin}`, { credentials: 'include', cache: 'no-store', signal })
  if (!r.ok) {
    const d = await r.json().catch(() => ({}))
    throw new Error(d.error || d.detail || (r.status === 401 || r.status === 403 ? 'Accès refusé. Vérifiez votre session et vos affectations.' : `Erreur serveur (${r.status})`))
  }
  return r
}

function ListeInscrits() {
  const [events, setEvents] = useState({ loading: true, items: [], error: null })
  const [selected, setEvenementId] = useState('')
  const [revision, setRevision] = useState(0)
  const [result, setResult] = useState(null)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState(null)
  const evenements = events.items
  const evenementId = selected || String(evenements[0]?.id || '')
  const current = result?.id === evenementId && result?.revision === revision ? result : null
  const donnees = current?.data || null
  const loading = Boolean(evenementId && !current)
  const erreur = events.error || current?.error || (exportError?.id === evenementId ? exportError.message : null)

  useEffect(() => {
    const controller = new AbortController()
    appeler('/payments/ats/events/', controller.signal).then(r => r.json()).then(items => {
      if (!Array.isArray(items)) throw new Error('Réponse invalide')
      if (!controller.signal.aborted) setEvents({ loading: false, items, error: null })
    }).catch(e => {
      if (!controller.signal.aborted) setEvents({ loading: false, items: [], error: e.message })
    })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!evenementId) return
    const controller = new AbortController()
    appeler(`/payments/ats/events/${evenementId}/registrations/`, controller.signal).then(r => r.json()).then(data => {
      if (!data.stats || !Array.isArray(data.registrations)) throw new Error('Réponse invalide')
      if (!controller.signal.aborted) setResult({ id: evenementId, revision, data })
    }).catch(e => {
      if (!controller.signal.aborted) setResult({ id: evenementId, revision, error: e.message })
    })
    return () => controller.abort()
  }, [evenementId, revision])

  async function exporter() {
    if (!evenementId || exporting) return
    setExporting(true)
    setExportError(null)
    try {
      const r = await appeler(`/payments/ats/events/${evenementId}/export/`)
      if (!r.headers.get('content-type')?.includes('text/csv')) throw new Error('Format CSV invalide')
      const url = URL.createObjectURL(await r.blob())
      const lien = document.createElement('a')
      lien.href = url
      lien.download = `inscrits-evenement-${evenementId}.csv`
      document.body.appendChild(lien)
      lien.click()
      lien.remove()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    } catch (e) {
      setExportError({ id: evenementId, message: e.message })
    } finally {
      setExporting(false)
    }
  }

  if (events.loading) return <p role="status">Chargement des événements...</p>
  if (!evenements.length && !erreur) return <p>Aucun événement ne vous est affecté.</p>

  return (
    <div>
      {evenements.length > 1 && (
        <select value={evenementId} onChange={(e) => setEvenementId(e.target.value)}>
          {evenements.map((ev) => (
            <option key={ev.id} value={ev.id}>{ev.title}</option>
          ))}
        </select>
      )}
      {evenements.length === 1 && <p style={{ fontWeight: 600 }}>{evenements[0].title}</p>}

      {erreur && <p role="alert" style={{ color: '#b91c1c' }}>{erreur}</p>}

      {loading && <p role="status">Chargement...</p>}
      {donnees && !loading && (
        <>
          <p>
            <strong>{donnees.stats.present}</strong> présents sur{' '}
            <strong>{donnees.stats.registered}</strong> inscrits
            {' '}({donnees.stats.paid} payés)
          </p>

          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" onClick={() => setRevision((n) => n + 1)}>Actualiser</button>
            <button type="button" onClick={exporter} disabled={exporting}>Exporter CSV</button>
          </div>

          <div style={{ overflowX: 'auto', marginTop: 12 }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 14 }}>
              <thead>
                <tr style={{ textAlign: 'left' }}>
                  <th>Nom</th>
                  <th>Catégorie</th>
                  <th>Paiement</th>
                  <th>Présence</th>
                </tr>
              </thead>
              <tbody>
                {donnees.registrations.map((r) => (
                  <tr key={r.reference} style={{ borderTop: '1px solid #e5e7eb' }}>
                    <td>{r.full_name}</td>
                    <td>{r.category}</td>
                    <td>{STATUTS[r.payment_status] || r.payment_status}</td>
                    <td>{r.present ? 'Présent' : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  )
}

export default ListeInscrits