import { useEffect, useState } from 'react'
import './Editions.css'
import Archivage from './Archivage'

const API = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/+$/, '')
const EVENT_ID = Number(new URLSearchParams(window.location.search).get('event')) || 1

const DOCUMENTS = [
  {
    cle: 'participants-pdf',
    titre: 'Liste des participants',
    detail: 'Par catégorie, avec mode, statut de paiement et présence.',
    format: 'PDF',
    chemin: 'participants.pdf',
    fichier: 'liste-des-participants.pdf',
  },
  {
    cle: 'participants-csv',
    titre: 'Liste des participants',
    detail: 'Pour Excel : même contenu, exploitable et triable.',
    format: 'CSV',
    chemin: 'participants.csv',
    fichier: 'liste-des-participants.csv',
  },
  {
    cle: 'emargement',
    titre: "Feuille d'émargement",
    detail: 'Participants en présentiel dont le paiement est confirmé.',
    format: 'PDF',
    chemin: 'emargement.pdf',
    fichier: 'feuille-emargement.pdf',
  },
  {
    cle: 'resumes',
    titre: 'Livre des résumés',
    detail: 'Communications acceptées dont un auteur est inscrit et a payé.',
    format: 'PDF',
    chemin: 'abstracts.pdf',
    fichier: 'livre-des-resumes.pdf',
    besoinCommunications: true,
  },
  {
    cle: 'actes',
    titre: "Livre d'actes",
    detail: 'Versions finales des communications retenues, avec sommaire.',
    format: 'PDF',
    chemin: 'actes.pdf',
    fichier: 'livre-d-actes.pdf',
    besoinCommunications: true,
  },
  {
    cle: 'hebergements',
    titre: 'Hébergements réservés',
    detail: 'Réservations en résidence universitaire, par résidence.',
    format: 'CSV',
    chemin: 'lodging.csv',
    fichier: 'hebergements.csv',
  },
  {
    cle: 'rapport-final',
    titre: 'Rapport final',
    detail: 'Bilans participatif, financier (budget et recettes) et scientifique.',
    format: 'PDF',
    chemin: 'rapport-final.pdf',
    fichier: 'rapport-final.pdf',
  },
  {
    cle: 'archive',
    titre: "Archive de l'événement",
    detail: 'Tous les documents officiels et une fiche de métadonnées avec empreintes.',
    format: 'ZIP',
    chemin: 'archive.zip',
    fichier: 'archive-evenement.zip',
  },
]

const STATUTS_ATTENTE = {
  WAITING: 'En attente',
  NOTIFIED: 'Place proposée',
  EXPIRED: 'Délai dépassé',
  CONVERTED: 'Inscrit',
}

async function lire(chemin) {
  const r = await fetch(`${API}/payments/org/events/${EVENT_ID}/${chemin}`, {
    credentials: 'include',
    cache: 'no-store',
  })
  if (!r.ok) {
    const d = await r.json().catch(() => ({}))
    const message =
      r.status === 401
        ? 'Session requise : connectez-vous avec un compte organisateur.'
        : r.status === 403
          ? "Accès refusé : seuls l'organisateur de l'événement et les validateurs peuvent consulter les éditions."
          : d.error || `Erreur serveur (${r.status})`
    throw new Error(message)
  }
  return r
}

const GROUPES = [
  ['EVALUATOR', 'Évaluateurs'],
  ['ORGANIZER', "Comité d'organisation"],
  ['VOLUNTEER', 'Bénévoles'],
  ['PRESENTER', 'Communications'],
]

function Editions() {
  const [resume, setResume] = useState(null)
  const [attestations, setAttestations] = useState(null)
  const [places, setPlaces] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [encours, setEncours] = useState(null)

  useEffect(() => {
    let actif = true
    lire('editions/')
      .then((r) => r.json())
      .then((d) => actif && setResume(d))
      .catch((e) => actif && setErreur(e.message))
    lire('attestations/')
      .then((r) => r.json())
      .then((d) => actif && setAttestations(d.attestations))
      .catch(() => actif && setAttestations([]))
    lire('waitlist/')
      .then((r) => r.json())
      .then((d) => actif && setPlaces(d))
      .catch(() => actif && setPlaces(null))
    return () => {
      actif = false
    }
  }, [])

  const telecharger = async (doc) => {
    setErreur(null)
    setEncours(doc.cle)
    try {
      const r = await lire(doc.chemin)
      const blob = await r.blob()
      const url = URL.createObjectURL(blob)
      const lien = document.createElement('a')
      lien.href = url
      lien.download = doc.fichier
      document.body.appendChild(lien)
      lien.click()
      lien.remove()
      URL.revokeObjectURL(url)
    } catch (e) {
      setErreur(e.message)
    } finally {
      setEncours(null)
    }
  }

  const chiffres = resume && [
    ['Inscrits', resume.participants],
    ['Payés', resume.paid],
    ['Présents', resume.present],
    ['Communications', resume.communications],
  ]

  return (
    <main className="editions">
      <header className="editions-entete">
        <p className="editions-surtitre">Éditions</p>
        <h1>{resume ? resume.event : 'Documents de la manifestation'}</h1>
        <p className="editions-sous">
          Générez les documents officiels de l'événement, toujours à jour.
        </p>
      </header>

      {erreur && (
        <p role="alert" className="editions-erreur">
          {erreur}
        </p>
      )}

      {chiffres && (
        <section className="editions-chiffres" aria-label="Chiffres clés">
          {chiffres.map(([libelle, valeur]) => (
            <div className="editions-chiffre" key={libelle}>
              <strong>{valeur}</strong>
              <span>{libelle}</span>
            </div>
          ))}
        </section>
      )}

      <section className="editions-liste" aria-label="Documents disponibles">
        {DOCUMENTS.map((doc) => {
          const indisponible =
            !resume || (doc.besoinCommunications && resume.communications === 0)
          return (
            <article className="editions-carte" key={doc.cle}>
              <span className={`editions-format ${doc.format.toLowerCase()}`}>{doc.format}</span>
              <div className="editions-texte">
                <h2>{doc.titre}</h2>
                <p>{doc.detail}</p>
                {doc.besoinCommunications && resume && resume.communications === 0 && (
                  <p className="editions-note">Aucune communication retenue pour le moment.</p>
                )}
              </div>
              <button
                type="button"
                onClick={() => telecharger(doc)}
                disabled={indisponible || encours !== null}
              >
                {encours === doc.cle ? 'Génération…' : 'Télécharger'}
              </button>
            </article>
          )
        })}
      </section>

      {places && places.capacity !== null && (
        <section className="editions-places" aria-label="Places en présentiel">
          <h2 className="editions-section-titre">Places en présentiel</h2>
          <div className="editions-chiffres">
            {[
              ['Capacité', places.capacity],
              ['Occupées', places.occupied],
              ['Réservées', places.reserved],
              ['Libres', places.free],
              ['En attente', places.waiting],
              ['Annulations', places.cancellations],
            ].map(([libelle, valeur]) => (
              <div className="editions-chiffre" key={libelle}>
                <strong>{valeur}</strong>
                <span>{libelle}</span>
              </div>
            ))}
          </div>
          {Number(places.refunds_due) > 0 && (
            <p className="editions-note">
              Remboursements à effectuer : {places.refunds_due} DA.
            </p>
          )}
          {places.entries.length > 0 && (
            <ul className="editions-personnes">
              {places.entries.map((e, i) => (
                <li className="editions-personne" key={`${e.name}-${i}`}>
                  <div>
                    <strong>
                      {i + 1}. {e.name}
                    </strong>
                    <span>{e.category}</span>
                  </div>
                  <span className={`editions-statut ${e.status.toLowerCase()}`}>
                    {STATUTS_ATTENTE[e.status] || e.status}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}
      <Archivage />
      <section className="editions-attestations" aria-label="Attestations">
        <h2 className="editions-section-titre">Attestations</h2>
        <p className="editions-section-aide">
          Chaque attestation porte un QR code vérifiable publiquement. Les évaluateurs
          apparaissent quand toutes leurs évaluations sont rendues ; le comité d'organisation
          et les bénévoles sont déclarés par l'organisateur.
        </p>

        {attestations && attestations.length === 0 && (
          <p className="editions-vide">Aucune attestation disponible pour le moment.</p>
        )}

        {attestations &&
          GROUPES.map(([kind, titre]) => {
            const personnes = attestations.filter((a) => a.kind === kind)
            if (personnes.length === 0) return null
            return (
              <div className="editions-groupe" key={kind}>
                <h3>
                  {titre} <span>({personnes.length})</span>
                </h3>
                <ul className="editions-personnes">
                  {personnes.map((p) => {
                    const cle = `${p.kind}-${p.ref_id}`
                    return (
                      <li className="editions-personne" key={cle}>
                        <div>
                          <strong>{p.name}</strong>
                          <span>{p.role}</span>
                        </div>
                        <button
                          type="button"
                          disabled={p.revoked || encours !== null}
                          onClick={() =>
                            telecharger({
                              cle,
                              chemin: `attestations/${p.kind}/${p.ref_id}.pdf`,
                              fichier: `attestation-${p.name.replace(/[^\p{L}\p{N}]+/gu, '-')}.pdf`,
                            })
                          }
                        >
                          {p.revoked ? 'Révoquée' : encours === cle ? 'Génération…' : 'Attestation (PDF)'}
                        </button>
                      </li>
                    )
                  })}
                </ul>
              </div>
            )
          })}
      </section>
    </main>
  )
}

export default Editions