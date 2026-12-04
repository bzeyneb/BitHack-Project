import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  useNavigate,
  useParams,
} from 'react-router-dom'

// Shared layout
import MainLayout from './components/layout/MainLayout'
import Home from './pages/Home'

// Module M3
import CallForPapers from './modules/m3/pages/author/CallForPapers'
import AuthorDashboard from './modules/m3/pages/author/AuthorDashboard'
import ReviewerDashboard from './modules/m3/pages/reviewer/ReviewerDashboard'
import PresidentDashboard from './modules/m3/pages/president/PresidentDashboard'

// Module M4
import Inscription from './Module/M4/Inscription'

// Module M5
import Pointage from './Module/M5/Pointage'
import Verification from './Module/M5/Verification'

import { useState } from 'react'


// Author workspace
function AuthorPage() {
  const navigate = useNavigate()

  return (
    <AuthorDashboard
      onBack={() => navigate('/communications')}
    />
  )
}


// Certificate verification
function VerificationPage() {
  const { code } = useParams()
  const navigate = useNavigate()
  const [value, setValue] = useState('')
  const [error, setError] = useState('')

  const handleSubmit = (event) => {
    event.preventDefault()

    const verificationCode = value.trim()

    const uuidPattern =
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i

    if (!uuidPattern.test(verificationCode)) {
      setError('Veuillez saisir un code de vérification valide.')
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
          <p role="alert" className="scientia-form-error">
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


// Unknown route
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


// Application routes
export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<MainLayout />}>

          {/* Public routes */}
          <Route index element={<Home />} />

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

          {/* Temporary development workspaces */}
          {import.meta.env.DEV && (
            <>
              <Route
                path="auteur"
                element={<AuthorPage />}
              />

              <Route
                path="evaluateur"
                element={<ReviewerDashboard />}
              />

              <Route
                path="comite"
                element={<PresidentDashboard />}
              />

              <Route
                path="pointage"
                element={<Pointage />}
              />
            </>
          )}

          <Route path="*" element={<NotFound />} />

        </Route>
      </Routes>
    </BrowserRouter>
  )
}