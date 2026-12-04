import { useEffect, useState } from 'react'

const API = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')
const EVENT_ID = Number(new URLSearchParams(window.location.search).get('event')) || 1
const URL_DEPOTS = `${API}/payments/org/events/${EVENT_ID}/depots/`

const CIBLES = [
  {
    cle: 'BIB',
    titre: 'Archivage BIB',
    detail: "Dépose le livre d'actes et ses métadonnées dans la bibliothèque (simulation).",
    bouton: 'Archiver dans BIB',
  },
  {
    cle: 'ASJP',
    titre: 'Indexation ASJP',
    detail: "Transmet les actes pour indexation et attribution d'un DOI (simulation).",
    bouton: "Envoyer à l'ASJP",
  },
]

const jetonCsrf = () => {
  const m = document.cookie.match(/(?:^|; )csrftoken=([^;]*)/)
  return m ? decodeURIComponent(m[1]) : ''
}

// Archivage BIB puis envoi ASJP des actes (D-05, API simulées).
export default function Archivage() {
  const [etat, setEtat] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [encours, setEncours] = useState(null)

  useEffect(() => {
    let actif = true
    fetch(URL_DEPOTS, { credentials: 'include', cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => actif && setEtat(d))
      .catch(() => actif && setEtat(null))
    return () => {
      actif = false
    }
  }, [])

  const deposer = async (cible) => {
    setErreur(null)
    setEncours(cible)
    try {
      const r = await fetch(URL_DEPOTS, {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': jetonCsrf() },
        body: JSON.stringify({ target: cible }),
      })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) {
        setErreur(d.error || 'Dépôt impossible')
        return
      }
      setEtat((e) => ({
        ...e,
        deposits: [...e.deposits.filter((x) => x.target !== d.target), d],
      }))
    } catch {
      setErreur('Serveur injoignable')
    } finally {
      setEncours(null)
    }
  }

  if (!etat) return null
  const fait = (cle) => etat.deposits.find((d) => d.target === cle)

  return (
    <section className="editions-archivage" aria-label="Archivage des actes">
      <h2 className="editions-section-titre">Archivage des actes</h2>
      <p className="editions-section-aide">
        Après l'événement, le livre d'actes est archivé dans BIB puis transmis à l'ASJP. Ces deux
        services sont simulés : les références et le DOI sont fictifs.
      </p>

      {erreur && (
        <p role="alert" className="editions-erreur">
          {erreur}
        </p>
      )}

      <div className="editions-liste">
        {CIBLES.map((c) => {
          const depot = fait(c.cle)
          const bloque =
            etat.communications === 0 || (c.cle === 'ASJP' && !fait('BIB')) || encours !== null
          return (
            <article className="editions-carte" key={c.cle}>
              <span className={`editions-format ${depot ? 'csv' : 'zip'}`}>{c.cle}</span>
              <div className="editions-texte">
                <h2>{c.titre}</h2>
                <p>{c.detail}</p>
                {depot && (
                  <p className="editions-reference">
                    {depot.reference}
                    {depot.doi && ` · DOI ${depot.doi}`}
                  </p>
                )}
                {!depot && etat.communications === 0 && (
                  <p className="editions-note">Aucune communication retenue pour le moment.</p>
                )}
                {!depot && c.cle === 'ASJP' && etat.communications > 0 && !fait('BIB') && (
                  <p className="editions-note">L'archivage BIB doit être fait d'abord.</p>
                )}
              </div>
              {depot ? (
                <span className="editions-statut converted">Déposé</span>
              ) : (
                <button type="button" disabled={bloque} onClick={() => deposer(c.cle)}>
                  {encours === c.cle ? 'Envoi…' : c.bouton}
                </button>
              )}
            </article>
          )
        })}
      </div>
    </section>
  )
}