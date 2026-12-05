import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../auth/AuthContext'
import './dashboards.css'

const API = import.meta.env.VITE_API_BASE_URL || '/api'

const money = (value) => `${Number(value).toLocaleString('fr-FR')} DA`

function Cards({ totals }) {
  const cards = [
    ['Manifestations', totals.events],
    ['Soumissions', totals.submissions],
    ['Évaluations rendues', `${totals.reviews_done}/${totals.reviews_expected} (${totals.review_progress} %)`],
    ['Inscrits', totals.registrations],
    ['Taux de paiement', `${totals.payment_rate} %`],
    ['Présents', totals.present],
    ['Budget prévisionnel', money(totals.estimated_budget)],
    ['Budget accordé', money(totals.approved_budget)],
    ['Recettes', money(totals.revenue)],
  ]

  return (
    <div className="tb-cards">
      {cards.map(([label, value]) => (
        <article key={label}>
          <span>{label}</span>
          <strong>{value}</strong>
        </article>
      ))}
    </div>
  )
}

function Breakdown({ title, data }) {
  const entries = Object.entries(data)

  return (
    <article className="tb-panel">
      <h3>{title}</h3>
      {entries.length === 0 && <p>Aucune donnée.</p>}
      <ul>
        {entries.map(([label, count]) => (
          <li key={label}>
            <span>{label}</span>
            <strong>{count}</strong>
          </li>
        ))}
      </ul>
    </article>
  )
}

function Table({ title, rows, columns }) {
  return (
    <article className="tb-panel">
      <h3>{title}</h3>
      <div className="tb-scroll">
        <table>
          <thead>
            <tr>
              {columns.map(([label]) => <th key={label}>{label}</th>)}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id ?? row.name}>
                {columns.map(([label, render]) => <td key={label}>{render(row)}</td>)}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </article>
  )
}

const facultyColumns = [
  ['Faculté', (r) => r.name],
  ['Manifestations', (r) => r.events],
  ['Conf. internationales', (r) => r.international_conferences],
  ['Conf. nationales', (r) => r.national_conferences],
  ['Inscrits', (r) => r.registrations],
  ['Budget prévisionnel', (r) => money(r.estimated_budget)],
  ['Recettes', (r) => money(r.revenue)],
]

const eventColumns = [
  ['Manifestation', (r) => r.title],
  ['Entité', (r) => r.entity],
  ['Statut', (r) => r.status_label],
  ['Soumissions', (r) => r.submissions],
  ['Inscrits', (r) => r.registrations],
  ['Payés', (r) => `${r.paid}/${r.payable}`],
  ['Présents', (r) => r.present],
  ['Budget prévisionnel', (r) => money(r.estimated_budget)],
  ['Recettes', (r) => money(r.revenue)],
]

// Réservé à l'organisateur : le serveur refuse les autres comptes.
const exportColumn = [
  'Participants',
  (r) => (
    <div className="tb-links">
      <a className="tb-btn" href={`${API}/payments/ats/events/${r.id}/export/`}>CSV</a>
      <a className="tb-btn" href={`${API}/programs/events/${r.id}/participants.pdf`}>Liste PDF</a>
      <a className="tb-btn" href={`${API}/programs/events/${r.id}/emargement.pdf`}>Émargement</a>
      <Link className="tb-btn" to={`/archivage/${r.id}`}>Éditions</Link>
    </div>
  ),
]

function Dashboard({ scope }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true

    fetch(`${API}/dashboards/${scope}/`, { credentials: 'include' })
      .then(async (response) => {
        const body = await response.json()
        if (!response.ok) {
          throw new Error(body.detail || `Erreur ${response.status}`)
        }
        if (active) setData(body)
      })
      .catch((err) => {
        if (active) setError(err.message)
      })

    return () => {
      active = false
    }
  }, [scope])

  if (error) return <p role="alert">{error}</p>
  if (!data) return <p role="status">Chargement…</p>

  return (
    <>
      <h2>{data.scope}</h2>
      <Cards totals={data.totals} />
      <div className="tb-grid">
        <Breakdown title="Manifestations par statut" data={data.totals.events_by_status} />
        <Breakdown title="Soumissions par statut" data={data.totals.submissions_by_status} />
        <Breakdown title="Inscrits par catégorie" data={data.totals.registrations_by_category} />
      </div>
      {data.faculties && (
        <Table title="Comparaison entre facultés" rows={data.faculties} columns={facultyColumns} />
      )}
      <Table
        title="Détail par manifestation"
        rows={data.events}
        columns={scope === 'organizer' ? [...eventColumns, exportColumn] : eventColumns}
      />
    </>
  )
}

export default function DashboardsPage() {
  const { hasRole } = useAuth()

  const tabs = [
    hasRole('N3') && ['rectorate', 'Rectorat'],
    hasRole('N2') && ['faculty', 'Faculté'],
    hasRole('A2', 'N1', 'N4') && ['organizer', 'Organisateur'],
  ].filter(Boolean)

  const [scope, setScope] = useState(tabs[0]?.[0] || 'organizer')

  return (
    <section className="tb-page">
      <h1>Tableaux de bord</h1>
      {tabs.length > 1 && (
        <nav className="tb-tabs">
          {tabs.map(([key, label]) => (
            <button key={key} type="button" aria-pressed={scope === key} onClick={() => setScope(key)}>
              {label}
            </button>
          ))}
        </nav>
      )}
      <Dashboard key={scope} scope={scope} />
    </section>
  )
}
