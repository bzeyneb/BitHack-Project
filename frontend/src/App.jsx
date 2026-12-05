
import { useState } from 'react'

import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  Navigate,
  useNavigate,
  useParams,
  useLocation,
  useSearchParams,
} from 'react-router-dom'
import ProgramDashboard from './modules/programs/pages/ProgramDashboard'
import PublicProgram from './modules/programs/pages/PublicProgram'
// Authentication commune
import AuthProvider from './auth/AuthProvider'
import ProtectedRoute from './auth/ProtectedRoute'
import { useAuth } from './auth/AuthContext'

// Layout commun
import MainLayout from './components/layout/MainLayout'
import Home from './pages/Home'

// Module M1
import Login from './modules/M1/Login'
import ActivateAccount from './modules/M1/ActivateAccount'
import Dashboard from './modules/M1/Dashboard'
import ValidationQueue from './modules/validation/ValidationQueue'
import AgendaPage from './modules/agenda/AgendaPage'
import N3Validation from './modules/M1/N3Validation'
import ResearcherSpace from './modules/M1/ResearcherSpace'

// Module M2
import PublicEvents from './modules/M2/PublicEvents'
import PublicEventDetails from './modules/M2/PublicEventDetails'

// Module M3
import CallForPapers from './modules/m3/pages/author/CallForPapers'
import AuthorDashboard from './modules/m3/pages/author/AuthorDashboard'
import ReviewerDashboard from './modules/m3/pages/reviewer/ReviewerDashboard'
import PresidentDashboard from './modules/m3/pages/president/PresidentDashboard'

// Module M4
import Inscription from './Module/M4/Inscription'

// Module M7 : tableaux de bord
import DashboardsPage from './modules/dashboards/DashboardsPage'

// Module M5 : notifications
import NotificationsPage from './modules/notifications/NotificationsPage'
import useUnreadCount from './modules/notifications/useUnreadCount'

// Module M5
import Pointage from './Module/M5/Pointage'
import Verification from './Module/M5/Verification'
import VerificationInscription from './Module/M5/VerificationInscription'
import AttestationsPage from './modules/attestations/AttestationsPage'
import CreateAccountPage from './modules/accounts/CreateAccountPage'

import './modules/M1/M1.css'


// ==========================================
// LOGIN COMMUN
// ==========================================

function LoginPage() {
  const {
    user,
    loading,
    error,
    handleLogin,
  } = useAuth()

  const navigate = useNavigate()
  const location = useLocation()

  const from = location.state?.from

  const destination =
    from?.pathname && from.pathname !== '/login'
      ? `${from.pathname}${from.search || ''}${from.hash || ''}`
      : '/'

  if (loading) {
    return (
      <div className="m1-session-loading">
        <div className="m1-loading-spinner" />
        <h3>Vérification de votre session...</h3>
      </div>
    )
  }

  if (user) {
    return <Navigate to={destination} replace />
  }

  function onLogin(data) {
    handleLogin(data)
    navigate(destination, { replace: true })
  }

  return (
    <>
      {error && <p role="alert">{error}</p>}

      <Login onLogin={onLogin} />
    </>
  )
}


// ==========================================
// ACTIVATION EXTERNE
// ==========================================

function ActivationPage() {
  const { token } = useParams()

  return <ActivateAccount token={token} />
}


// ==========================================
// COMPATIBILITÉ ANCIENS LIENS M1 / M2
// ==========================================

function HomePage() {
  const [params] = useSearchParams()

  const invitationToken = params.get('invitation')
  const publicEventSlug = params.get('publicEvent')

  if (invitationToken) {
    return (
      <Navigate
        to={`/activation/${encodeURIComponent(invitationToken)}`}
        replace
      />
    )
  }

  if (publicEventSlug) {
    return (
      <Navigate
        to={`/manifestations/${encodeURIComponent(publicEventSlug)}`}
        replace
      />
    )
  }

  if (
    params.has('publicEvents') ||
    params.has('publicEvent')
  ) {
    return <Navigate to="/manifestations" replace />
  }

  return <Home />
}


// ==========================================
// MODULE M1 — ESPACES PRIVÉS
// ==========================================

function M1Workspace({ space }) {
  const {
    user,
    handleLogout,
    loggingOut,
    error,
    hasRole,
  } = useAuth()

  const navigate = useNavigate()
  const unread = useUnreadCount(user?.id)

  async function onLogout() {
    try {
      await handleLogout()
      navigate('/login', { replace: true })
    } catch {
      // L'erreur est affichée via AuthProvider.
    }
  }

  return (
    <>
      <div className="m1-session-bar">

        <div className="m1-session-user">
          <div>
            <strong>{user.full_name}</strong>
            <small>{user.institution}</small>
          </div>
        </div>

        <nav className="m1-space-switcher">

          {hasRole('A2', 'N1', 'N2', 'N3', 'N4') && (
            <Link to="/tableaux-de-bord" className="m1-space-button">
              Tableaux de bord
            </Link>
          )}

          <Link to="/agenda" className="m1-space-button">
            Agenda
          </Link>

          {hasRole('N1', 'N4') && (
            <Link to="/validation-n1" className="m1-space-button">
              Validation N1
            </Link>
          )}

          <Link to="/notifications" className="m1-space-button">
            Notifications
            {unread > 0 && <span className="notif-badge">{unread}</span>}
          </Link>

          <Link to="/" className="m1-space-button">
            Portail public
          </Link>

          {hasRole('A2', 'N1', 'N2', 'N3', 'N4') && (
            <Link
              to="/organisateur"
              className="m1-space-button"
            >
              Organisateur
            </Link>
          )}

          {hasRole('N2') && (
            <Link
              to="/validation-n2"
              className="m1-space-button"
            >
              Faculté
            </Link>
          )}

          {hasRole('N3') && (
            <Link
              to="/validation-n3"
              className="m1-space-button"
            >
              Rectorat
            </Link>
          )}

          {user.has_committee_access && (
            <Link
              to="/chercheur"
              className="m1-space-button"
            >
              Espace chercheur
            </Link>
          )}

          <Link
            to="/auteur"
            className="m1-space-button"
          >
            Mes communications
          </Link>

        </nav>

        <button
          type="button"
          className="m1-logout"
          onClick={onLogout}
          disabled={loggingOut}
        >
          {loggingOut
            ? 'Déconnexion...'
            : 'Déconnexion'}
        </button>

      </div>

      {error && (
        <p role="alert" className="researcher-error">
          {error}
        </p>
      )}

      {space === 'organizer' && (
        <Dashboard user={user} />
      )}


      {space === 'n3' && <N3Validation />}

      {space === 'researcher' && (
        <ResearcherSpace user={user} />
      )}
    </>
  )
}


// ==========================================
// MODULE M2 — DÉTAIL PUBLIC
// ==========================================

function PublicEventPage() {
  const { slug } = useParams()

  return <PublicEventDetails slug={slug} />
}


// ==========================================
// MODULE M3 — ESPACE AUTEUR
// ==========================================

function AuthorPage() {
  const navigate = useNavigate()

  return (
    <AuthorDashboard
      onBack={() => navigate('/communications')}
    />
  )
}


// ==========================================
// MODULE M5 — VÉRIFICATION
// ==========================================

function VerificationPage() {
  const { code } = useParams()
  const navigate = useNavigate()

  const [value, setValue] = useState('')
  const [error, setError] = useState('')

  function handleSubmit(event) {
    event.preventDefault()

    const verificationCode = value.trim()

    const uuidPattern =
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

    if (!uuidPattern.test(verificationCode)) {
      setError(
        'Veuillez saisir un code de vérification valide.'
      )
      return
    }

    setError('')
    navigate(`/verification/${verificationCode}`)
  }

  if (code) {
    return <Verification code={code} />
  }

  return (
    <section className="scientia-verification-card">

      <h2>Vérifier une attestation</h2>

      <p>
        Saisissez le code unique figurant sur
        votre attestation scientifique.
      </p>

      <form onSubmit={handleSubmit}>

        <label htmlFor="verification-code">
          Code de vérification
        </label>

        <input
          id="verification-code"
          type="text"
          value={value}
          onChange={(event) => {
            setValue(event.target.value)
            setError('')
          }}
          placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
          required
          autoComplete="off"
        />

        {error && (
          <p
            role="alert"
            className="scientia-form-error"
          >
            {error}
          </p>
        )}

        <button type="submit">
          Vérifier l'attestation
        </button>

      </form>
    </section>
  )
}


// ==========================================
// PAGE 404
// ==========================================

function NotFound() {
  return (
    <section className="scientia-verification-card">
      <h2>404 — Page introuvable</h2>

      <p>
        La page demandée n'existe pas ou
        n'est pas encore disponible.
      </p>

      <Link
        to="/"
        className="scientia-primary-link"
      >
        Retour à l'accueil
      </Link>
    </section>
  )
}


// ==========================================
// ROUTES DE L'APPLICATION
// ==========================================

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>

        <Routes>

          {/* Authentification */}

          <Route
            path="/login"
            element={<LoginPage />}
          />

          <Route
            path="/creer-compte"
            element={<CreateAccountPage />}
          />

          <Route
            path="/activation/:token"
            element={<ActivationPage />}
          />


          {/* M1 — Layout original conservé */}

          <Route
            path="/organisateur"
            element={
              <ProtectedRoute allowedRoles={['A2', 'N1', 'N2', 'N3', 'N4']}>
                <M1Workspace space="organizer" />
              </ProtectedRoute>
            }
          />

          <Route
            path="/validation-n3"
            element={
              <ProtectedRoute allowedRoles={['N3']}>
                <M1Workspace space="n3" />
              </ProtectedRoute>
            }
          />

          <Route
            path="/chercheur"
            element={
              <ProtectedRoute committeeRequired>
                <M1Workspace space="researcher" />
              </ProtectedRoute>
            }
          />


          {/* Layout commun M2 / M3 / M4 / M5 */}

          <Route element={<MainLayout />}>

            {/* Routes publiques */}

            <Route index element={<HomePage />} />

            <Route
              path="manifestations"
              element={<PublicEvents />}
            />

            <Route
              path="manifestations/:slug"
              element={<PublicEventPage />}
            />

            <Route
              path="communications"
              element={<CallForPapers />}
            />

            <Route
              path="inscription"
              element={<Inscription />}
            />

            <Route
              path="verification"
              element={<VerificationPage />}
            />

            <Route
              path="verification/:code"
              element={<VerificationPage />}
            />


            <Route
              path="tableaux-de-bord"
              element={
                <ProtectedRoute allowedRoles={['A2', 'N1', 'N2', 'N3', 'N4']}>
                  <DashboardsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="verifier-inscription/:reference"
              element={<VerificationInscription />}
            />

            <Route path="agenda" element={<AgendaPage />} />

            <Route
              path="validation-n1"
              element={
                <ProtectedRoute allowedRoles={['N1', 'N4']}>
                  <ValidationQueue level="n1" />
                </ProtectedRoute>
              }
            />

            <Route
              path="validation-n2"
              element={
                <ProtectedRoute allowedRoles={['N2']}>
                  <ValidationQueue level="n2" />
                </ProtectedRoute>
              }
            />

            <Route
              path="attestations"
              element={
                <ProtectedRoute>
                  <AttestationsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="notifications"
              element={
                <ProtectedRoute>
                  <NotificationsPage />
                </ProtectedRoute>
              }
            />

            {/* Routes protégées M3 */}

            <Route
              path="auteur"
              element={
                <ProtectedRoute>
                  <AuthorPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/planning-scientifique"
              element={
                <ProtectedRoute allowedRoles={['A2', 'N1', 'N4']}>
                  <ProgramDashboard />
                </ProtectedRoute>
  }
/>

<Route
  path="/programme/:slug"
  element={<PublicProgram />}
/>


<Route
  path="evaluateur"
  element={
    <ProtectedRoute reviewerRequired>
      <ReviewerDashboard />
    </ProtectedRoute>
  }
/>

<Route
  path="comite"
  element={
    <ProtectedRoute presidentRequired>
      <PresidentDashboard />
    </ProtectedRoute>
  }
/>



            {/* Route protégée M5 */}

            <Route
              path="pointage"
              element={
                <ProtectedRoute allowedRoles={['A3']}>
                  <Pointage />
                </ProtectedRoute>
              }
            />

            <Route
              path="*"
              element={<NotFound />}
            />

          </Route>

        </Routes>

      </AuthProvider>
    </BrowserRouter>
  )
}
