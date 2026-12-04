
import { useEffect, useRef, useState } from 'react'
import { authorApi } from '../../api/m3Api'
import AnonymityGuard from '../../components/AnonymityGuard'
import '../../styles/m3.css'
import '../../styles/submission-wizard.css'

const STEPS = [
  'Article',
  'Auteurs',
  'Documents',
  'Confirmation',
]

const MAX_FILE_SIZE = 10 * 1024 * 1024

const emptyAuthor = () => ({
  full_name: '',
  email: '',
  institution: '',
})

function validatePdf(file, label) {
  if (!file) {
    return `${label} : fichier obligatoire.`
  }

  if (!file.name.toLowerCase().endsWith('.pdf')) {
    return `${label} : format PDF obligatoire.`
  }

  if (file.size === 0) {
    return `${label} : fichier vide.`
  }

  if (file.size > MAX_FILE_SIZE) {
    return `${label} : taille maximale de 10 Mo.`
  }

  return null
}

export default function SubmissionWizard({ event, onClose }) {
  const [step, setStep] = useState(0)

  const [article, setArticle] = useState({
    theme: '',
    title: '',
    abstract: '',
    keywords: '',
  })

  const [authors, setAuthors] = useState([emptyAuthor()])

  const [institutions, setInstitutions] = useState([])
  const [loadingInstitutions, setLoadingInstitutions] =
    useState(true)

  const [institutionError, setInstitutionError] = useState('')
  const [retry, setRetry] = useState(0)

  const [originalFile, setOriginalFile] = useState(null)
  const [anonymousFile, setAnonymousFile] = useState(null)
  // Smart Anonymity Guard
  const [anonymityReport, setAnonymityReport] = useState(null)
  const [analyzing, setAnalyzing] = useState(false)
  const [analysisError, setAnalysisError] = useState('')

  const analysisController = useRef(null)

  const canContinueAnonymity =
    !analyzing &&
    !analysisError &&
    ['LOW', 'MEDIUM'].includes(
      anonymityReport?.risk_level
    )

  const [language, setLanguage] = useState('')
  const [preferredFormat, setPreferredFormat] = useState('')

  const abstractWordCount = article.abstract.trim()
    ? article.abstract.trim().split(/\s+/u).length
    : 0

  const languageLabels = {
    FR: 'Fran\u00e7ais',
    EN: 'English',
    AR: '\u0627\u0644\u0639\u0631\u0628\u064a\u0629',
  }

  const formatLabels = {
    ORAL: 'Pr\u00e9sentation orale',
    POSTER: 'Poster scientifique',
  }

  const [confirmed, setConfirmed] = useState(false)
  const [anonymized, setAnonymized] = useState(false)

  const [errors, setErrors] = useState([])
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState(null)

  const [downloading, setDownloading] = useState(false)
  const [downloadError, setDownloadError] = useState('')

  const submitLock = useRef(false)

  useEffect(() => {
    const controller = new AbortController()

    authorApi.listInstitutions(controller.signal)
      .then(data => {
        setInstitutions(
          Array.isArray(data) ? data : data.results || []
        )
        setInstitutionError('')
      })
      .catch(error => {
        if (error.name !== 'AbortError') {
          setInstitutionError(error.message)
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setLoadingInstitutions(false)
        }
      })

    return () => controller.abort()
  }, [retry])

  function retryInstitutions() {
    setLoadingInstitutions(true)
    setInstitutionError('')
    setRetry(previous => previous + 1)
  }

  useEffect(() => {
    return () => {
      analysisController.current?.abort()
      analysisController.current = null
    }
  }, [])

  function resetAnonymityAnalysis() {
    analysisController.current?.abort()
    analysisController.current = null

    setAnonymityReport(null)
    setAnalysisError('')
    setAnalyzing(false)
    setAnonymized(false)
    setConfirmed(false)
  }

  function updateArticle(field, value) {
    resetAnonymityAnalysis()
    setArticle(previous => ({
      ...previous,
      [field]: value,
    }))
  }

  function updateAuthor(index, field, value) {
    resetAnonymityAnalysis()
    setAuthors(previous =>
      previous.map((author, position) =>
        position === index
          ? { ...author, [field]: value }
          : author
      )
    )
  }

  function addAuthor() {
    resetAnonymityAnalysis()
    setAuthors(previous => [
      ...previous,
      emptyAuthor(),
    ])
  }

  function removeAuthor(index) {
    if (index === 0) return
    resetAnonymityAnalysis()

    setAuthors(previous =>
      previous.filter((_, position) => position !== index)
    )
  }

  function institutionName(id) {
    return institutions.find(
      item => String(item.id) === String(id)
    )?.name || 'Non renseignée'
  }

  function validateStep(currentStep) {
    const messages = []

    if (currentStep === 0) {
      if (!['FR', 'EN', 'AR'].includes(language)) {
        messages.push('Selectionnez la langue.')
      }

      if (!['ORAL', 'POSTER'].includes(preferredFormat)) {
        messages.push('Selectionnez le format de presentation.')
      }

      if (abstractWordCount > 300) {
        messages.push('Le resume est limite a 300 mots.')
      }

      if (!article.theme) {
        messages.push('Sélectionnez une thématique.')
      }

      if (!article.title.trim()) {
        messages.push('Le titre est obligatoire.')
      }

      if (article.title.trim().length > 500) {
        messages.push('Le titre est limité à 500 caractères.')
      }

      if (!article.abstract.trim()) {
        messages.push('Le résumé est obligatoire.')
      }

      if (!article.keywords.trim()) {
        messages.push('Les mots-clés sont obligatoires.')
      }
    }

    if (currentStep === 1) {
      const emails = new Set()

      if (loadingInstitutions || institutionError) {
        messages.push(
          'La liste des institutions doit être disponible.'
        )
      }

      authors.forEach((author, index) => {
        const label = `Auteur ${index + 1}`
        const email = author.email.trim().toLowerCase()

        if (!author.full_name.trim()) {
          messages.push(`${label} : nom obligatoire.`)
        }

        if (author.full_name.trim().length > 255) {
          messages.push(`${label} : nom trop long.`)
        }

        if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
          messages.push(`${label} : adresse e-mail invalide.`)
        }

        if (emails.has(email)) {
          messages.push(`${label} : adresse e-mail dupliquée.`)
        }

        emails.add(email)

        if (!institutions.some(
          item => String(item.id) === String(author.institution)
        )) {
          messages.push(`${label} : institution obligatoire.`)
        }
      })
    }

    if (currentStep === 2) {
      const originalError = validatePdf(
        originalFile,
        'Version originale'
      )

      const anonymousError = validatePdf(
        anonymousFile,
        'Version anonymisée'
      )

      if (originalError) messages.push(originalError)
      if (anonymousError) messages.push(anonymousError)
    }

    if (currentStep === 3) {
      if (!confirmed) {
        messages.push(
          'Confirmez l’exactitude des informations.'
        )
      }

      if (!anonymized) {
        messages.push(
          'Confirmez l’anonymisation du document.'
        )
      }
    }

    return messages
  }

    function nextStep() {
    if (step === 2 && !canContinueAnonymity) {
      setErrors([
        'Veuillez effectuer une analyse d’anonymat valide.'
      ])
      return
    }

    const messages = validateStep(step)

    setErrors(messages)

    if (messages.length === 0) {
      setStep(previous => Math.min(previous + 1, 3))
    }
  }

  function previousStep() {
    setErrors([])
    setStep(previous => Math.max(previous - 1, 0))
  }

    function buildSubmissionPayload() {
    return {
      event: event.id,
      theme: Number(article.theme),
      title: article.title.trim(),
      abstract: article.abstract.trim(),
      keywords: article.keywords.trim(),
      language,
      preferred_format: preferredFormat,

      authors: authors.map((author, index) => ({
        full_name: author.full_name.trim(),
        email: author.email.trim().toLowerCase(),
        institution: Number(author.institution),
        author_order: index + 1,
      })),

      original_file: originalFile,
      anonymous_file: anonymousFile,
    }
  }

  async function handleAnalyzeAnonymity() {
    if (analysisController.current || submitting) return

    for (let index = 0; index <= 2; index++) {
      const messages = validateStep(index)

      if (messages.length > 0) {
        setStep(index)
        setErrors(messages)
        return
      }
    }

    const controller = new AbortController()

    analysisController.current = controller

    setAnalyzing(true)
    setAnonymityReport(null)
    setAnalysisError('')
    setErrors([])
    setAnonymized(false)
    setConfirmed(false)

    try {
      const response = await authorApi.checkAnonymity(
        buildSubmissionPayload(),
        controller.signal
      )

      if (
        controller.signal.aborted ||
        analysisController.current !== controller
      ) {
        return
      }

      setAnonymityReport(response.anonymity_report)

    } catch (error) {
      if (
        controller.signal.aborted ||
        analysisController.current !== controller
      ) {
        return
      }

      const details = error.details

      if (error.status === 429) {
        setAnalysisError(
          'Trop de tentatives. Réessayez dans une minute.'
        )
      } else if (details?.anonymous_file) {
        const messages = details.anonymous_file

        setAnalysisError(
          Array.isArray(messages)
            ? messages.join(' — ')
            : String(messages)
        )
      } else {
        setAnalysisError(error.message)
      }

    } finally {
      if (analysisController.current === controller) {
        analysisController.current = null
        setAnalyzing(false)
      }
    }
  }

    async function handleSubmit() {
    if (submitLock.current || result) return

    if (!canContinueAnonymity) {
      setStep(2)
      setErrors([
        'Une analyse d’anonymat valide est obligatoire.'
      ])
      return
    }

    for (let index = 0; index < STEPS.length; index++) {
      const messages = validateStep(index)

      if (messages.length > 0) {
        setStep(index)
        setErrors(messages)
        return
      }
    }

    submitLock.current = true
    setSubmitting(true)
    setErrors([])

    try {
      const response = await authorApi.createSubmission(
        buildSubmissionPayload()
      )

      setAnonymityReport(response.anonymity_report)
      setResult(response.submission)

    } catch (error) {
      const details = error.details

      if (details?.anonymous_file) {
        resetAnonymityAnalysis()
        setStep(2)

        setAnalysisError(
          Array.isArray(details.anonymous_file)
            ? details.anonymous_file.join(' — ')
            : String(details.anonymous_file)
        )

        return
      }

      const messages =
        details &&
        typeof details === 'object' &&
        !Array.isArray(details)
          ? Object.entries(details).map(
              ([field, value]) =>
                `${field} : ${
                  typeof value === 'string'
                    ? value
                    : JSON.stringify(value)
                }`
            )
          : []

      setErrors(
        messages.length > 0
          ? messages
          : [error.message]
      )

    } finally {
      submitLock.current = false
      setSubmitting(false)
    }
  }
  async function handleDownloadReceipt() {
    setDownloading(true)
    setDownloadError('')

    try {
      await authorApi.downloadReceipt(
        result.id,
        result.reference
      )
    } catch (error) {
      setDownloadError(error.message)
    } finally {
      setDownloading(false)
    }
  }

  if (!event) {
    return (
      <div className="m3-app">
        <div className="m3-container m3-error">
          Aucun événement sélectionné.
        </div>
      </div>
    )
  }

  if (result) {
    return (
      <div className="m3-app m3-wizard">
        <main className="m3-container">
          <section className="m3-card m3-wizard-success">
            <div className="m3-wizard-success-icon">✓</div>

            <h1>Communication soumise avec succès !</h1>

            <p className="m3-muted">
              Votre communication a été enregistrée.
              Conservez votre référence de soumission.
            </p>

            <div className="m3-wizard-reference">
              <span>Référence unique</span>
              <strong>{result.reference}</strong>
            </div>

            <h3>{result.title}</h3>

            <p className="m3-muted">
              {languageLabels[result.language || language]}
              {' - '}
              {formatLabels[
                result.preferred_format || preferredFormat
              ]}
            </p>

            <span className="m3-badge m3-badge-success">
              Soumission enregistrée
            </span>

            <p className="m3-muted">
              Cet accusé de réception ne constitue pas
              une décision d’acceptation scientifique.
            </p>

            {downloadError && (
              <div className="m3-error" role="alert">
                {downloadError}
              </div>
            )}

            <button
              type="button"
              className="m3-btn m3-btn-primary"
              onClick={handleDownloadReceipt}
              disabled={downloading}
            >
              {downloading
                ? 'Téléchargement...'
                : 'Télécharger mon accusé de réception PDF'}
            </button>

            <button
              type="button"
              className="m3-btn m3-btn-outline"
              onClick={onClose}
            >
              Retour aux appels à communications
            </button>
          </section>
        </main>
      </div>
    )
  }

  if (!event.is_submission_open) {
    return (
      <div className="m3-app m3-wizard">
        <main className="m3-container">
          <section className="m3-card">
            <h2>Soumissions indisponibles</h2>
            <p>La période de soumission n’est pas ouverte.</p>

            <button
              type="button"
              className="m3-btn m3-btn-outline"
              onClick={onClose}
            >
              Retour
            </button>
          </section>
        </main>
      </div>
    )
  }

  return (
    <div className="m3-app m3-wizard">
      <main className="m3-container">

        <button
          type="button"
          className="m3-wizard-back"
          onClick={onClose}
          disabled={submitting}
        >
          ← Retour aux appels à communications
        </button>

        <header className="m3-wizard-heading">
          <span className="m3-wizard-eyebrow">
            UNISCIENCE · ESPACE CHERCHEUR
          </span>

          <h1>Soumettre une communication</h1>

          <p className="m3-muted">
            Complétez les quatre étapes de votre soumission.
          </p>
        </header>

        <div className="m3-wizard-event">
          <span>ÉVÉNEMENT SCIENTIFIQUE</span>
          <h3>{event.title}</h3>
          <p>{event.institution_name}</p>

          <span className="m3-wizard-security">
            Évaluation en double aveugle
          </span>
        </div>

        <section className="m3-card m3-wizard-card">

          <div className="m3-wizard-steps">
            {STEPS.map((label, index) => (
              <div
                key={label}
                className={
                  `m3-wizard-step ${
                    index === step
                      ? 'is-active'
                      : index < step
                        ? 'is-completed'
                        : ''
                  }`
                }
                aria-current={
                  index === step ? 'step' : undefined
                }
              >
                <span>
                  {index < step ? '✓' : index + 1}
                </span>

                <strong>{label}</strong>
              </div>
            ))}
          </div>

          <div
            className="m3-wizard-progress"
            role="progressbar"
            aria-label="Progression du formulaire"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={(step + 1) * 25}
          >
            <div
              style={{
                width: `${(step + 1) * 25}%`,
              }}
            />
          </div>

          <div className="m3-wizard-step-caption">
            Étape {step + 1} sur 4
          </div>

          {errors.length > 0 && (
            <div className="m3-error" role="alert">
              <strong>Veuillez vérifier les informations :</strong>

              <ul>
                {errors.map((message, index) => (
                  <li key={index}>{message}</li>
                ))}
              </ul>
            </div>
          )}

          {step === 0 && (
            <section className="m3-wizard-section">
              <h2>Informations scientifiques</h2>

              <p className="m3-muted">
                Présentez votre travail de recherche.
              </p>

              <label className="m3-wizard-field">
                Thématique *

                <select
                  className="m3-input"
                  value={article.theme}
                  onChange={e =>
                    updateArticle('theme', e.target.value)
                  }
                >
                  <option value="">
                    Sélectionner une thématique
                  </option>

                  {(event.themes || []).map(theme => (
                    <option key={theme.id} value={theme.id}>
                      {theme.name}
                    </option>
                  ))}
                </select>
              </label>

              <label className="m3-wizard-field">
                Titre de la communication *

                <input
                  className="m3-input"
                  maxLength={500}
                  value={article.title}
                  placeholder="Titre de votre recherche"
                  onChange={e =>
                    updateArticle('title', e.target.value)
                  }
                />

                <small>{article.title.length}/500</small>
              </label>

              <label className="m3-wizard-field">
                Langue de la communication *

                <select
                  className="m3-input"
                  value={language}
                  required
                  onChange={e => {
                    resetAnonymityAnalysis()
                    setLanguage(e.target.value)
                  }}
                >
                  <option value="">Choisir la langue</option>

                  {Object.entries(languageLabels).map(
                    ([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    )
                  )}
                </select>
              </label>

              <label className="m3-wizard-field">
                Format de presentation souhaite *

                <select
                  className="m3-input"
                  value={preferredFormat}
                  required
                  onChange={e => {
                    resetAnonymityAnalysis()
                    setPreferredFormat(e.target.value)
                  }}
                >
                  <option value="">Choisir le format</option>

                  {Object.entries(formatLabels).map(
                    ([value, label]) => (
                      <option key={value} value={value}>
                        {label}
                      </option>
                    )
                  )}
                </select>

                <small>
                  Le format definitif sera decide par
                  le president du comite scientifique.
                </small>
              </label>

              <label className="m3-wizard-field">
                Résumé scientifique *

                <textarea
                  className="m3-input"
                  rows={7}
                  value={article.abstract}
                  dir="auto"
                  aria-invalid={abstractWordCount > 300}
                  aria-describedby="abstract-word-count"
                  placeholder="Contexte, objectifs, méthodologie et résultats..."
                  onChange={e =>
                    updateArticle('abstract', e.target.value)
                  }
                />

                <small
                  id="abstract-word-count"
                  aria-live="polite"
                  style={{
                    color: abstractWordCount > 300
                      ? '#b91c1c'
                      : 'inherit',
                    fontWeight: 600,
                  }}
                >
                  {abstractWordCount} / 300 mots
                  {abstractWordCount > 300
                    ? ' - Limite depassee'
                    : ''}
                </small>

                <progress
                  value={Math.min(abstractWordCount, 300)}
                  max={300}
                  aria-label="Nombre de mots"
                  style={{ width: '100%' }}
                />

                {abstractWordCount > 300 && (
                  <small role="alert" style={{ color: '#b91c1c' }}>
                    Retirez {abstractWordCount - 300} mot(s).
                  </small>
                )}
              </label>

              <label className="m3-wizard-field">
                Mots-clés *

                <input
                  className="m3-input"
                  value={article.keywords}
                  placeholder="Deep Learning, IDS, Cybersecurity"
                  onChange={e =>
                    updateArticle('keywords', e.target.value)
                  }
                />

                <small>
                  Séparez les mots-clés par des virgules.
                </small>
              </label>
            </section>
          )}

          {step === 1 && (
            <section className="m3-wizard-section">
              <h2>Auteurs et affiliations</h2>

              <div className="m3-wizard-notice">
                <strong>Regle de soumission</strong>
                <p>
                  Maximum trois communications par auteur
                  principal et par manifestation.
                  Cette limite est controlee par le serveur.
                </p>
              </div>

              <p className="m3-muted">
                Identifiez les auteurs de la communication.
              </p>

              {loadingInstitutions && (
                <p>Chargement des institutions...</p>
              )}

              {institutionError && (
                <div className="m3-error" role="alert">
                  <p>{institutionError}</p>

                  <button
                    type="button"
                    className="m3-btn m3-btn-outline"
                    onClick={retryInstitutions}
                  >
                    Réessayer
                  </button>
                </div>
              )}

              {authors.map((author, index) => (
                <div
                  className="m3-wizard-author"
                  key={index}
                >
                  <div className="m3-wizard-author-header">
                    <h3>
                      {index === 0
                        ? 'Auteur principal'
                        : `Coauteur ${index}`}
                    </h3>

                    {index > 0 && (
                      <button
                        type="button"
                        className="m3-wizard-remove"
                        onClick={() => removeAuthor(index)}
                      >
                        Supprimer
                      </button>
                    )}
                  </div>

                  <label className="m3-wizard-field">
                    Nom complet *

                    <input
                      className="m3-input"
                      maxLength={255}
                      value={author.full_name}
                      onChange={e =>
                        updateAuthor(
                          index,
                          'full_name',
                          e.target.value
                        )
                      }
                    />
                  </label>

                  <label className="m3-wizard-field">
                    Adresse e-mail *

                    <input
                      type="email"
                      className="m3-input"
                      value={author.email}
                      onChange={e =>
                        updateAuthor(
                          index,
                          'email',
                          e.target.value
                        )
                      }
                    />
                  </label>

                  <label className="m3-wizard-field">
                    Institution *

                    <select
                      className="m3-input"
                      value={author.institution}
                      disabled={
                        loadingInstitutions ||
                        Boolean(institutionError)
                      }
                      onChange={e =>
                        updateAuthor(
                          index,
                          'institution',
                          e.target.value
                        )
                      }
                    >
                      <option value="">
                        Sélectionner une institution
                      </option>

                      {institutions.map(institution => (
                        <option
                          key={institution.id}
                          value={institution.id}
                        >
                          {institution.name}
                          {' — '}
                          {institution.country}
                        </option>
                      ))}
                    </select>
                  </label>
                </div>
              ))}

              <button
                type="button"
                className="m3-btn m3-btn-outline"
                onClick={addAuthor}
              >
                + Ajouter un coauteur
              </button>
            </section>
          )}

          {step === 2 && (
            <section className="m3-wizard-section">
              <h2>Documents scientifiques</h2>

              <p className="m3-muted">
                Déposez les deux versions de votre article.
              </p>

              {[
                {
                  label: 'Version originale',
                  file: originalFile,
                  setter: setOriginalFile,
                  description:
                    'Document complet avec auteurs et affiliations.',
                },
                {
                  label: 'Version anonymisée',
                  file: anonymousFile,
                  setter: setAnonymousFile,
                  description:
                    'Document destiné aux évaluateurs.',
                },
              ].map(item => (
                <label
                  className="m3-wizard-upload"
                  key={item.label}
                >
                  <span className="m3-wizard-file-icon">
                    PDF
                  </span>

                  <strong>{item.label} *</strong>

                  <small>{item.description}</small>

                  <input
                    type="file"
                    accept=".pdf,application/pdf"
                   onChange={e => {
                      resetAnonymityAnalysis()
                      item.setter(e.target.files?.[0] || null)
                     }}
                  />

                  {item.file ? (
                    <span className="m3-wizard-file-selected">
                      {item.file.name}
                      {' — '}
                      {(item.file.size / 1024).toFixed(1)} Ko
                    </span>
                  ) : (
                    <small>Format PDF · 10 Mo maximum</small>
                  )}
                </label>
              ))}

              <AnonymityGuard
                report={anonymityReport}
                loading={analyzing}
                error={analysisError}
                disabled={
                  !originalFile ||
                  !anonymousFile ||
                  submitting
                }
                onAnalyze={handleAnalyzeAnonymity}
              />

              <div className="m3-wizard-notice">
                <strong>Confidentialité scientifique</strong>

                <p>
                  Supprimez les noms, affiliations,
                  adresses e-mail et autres informations
                  identifiantes de la version anonymisée.
                  La suppression des métadonnées ne garantit
                  pas à elle seule un anonymat complet.
                </p>
              </div>
            </section>
          )}

          {step === 3 && (
            <section className="m3-wizard-section">
              <h2>Vérification finale</h2>

              <p className="m3-muted">
                Vérifiez votre communication avant l’envoi.
              </p>

              <div className="m3-wizard-summary">
                <h3>Article scientifique</h3>

                <small>Thématique</small>

                <strong>
                  {event.themes?.find(
                    theme =>
                      String(theme.id) === article.theme
                  )?.name}
                </strong>

                <small>Langue</small>
                <strong>{languageLabels[language]}</strong>

                <small>Format souhaite</small>
                <strong>{formatLabels[preferredFormat]}</strong>

                <small>Titre</small>
                <strong>{article.title}</strong>

                <small>
                  Résumé ({abstractWordCount} / 300 mots)
                </small>
                <p>{article.abstract}</p>

                <small>Mots-clés</small>
                <p>{article.keywords}</p>
              </div>

              <div className="m3-wizard-summary">
                <h3>Auteurs ({authors.length})</h3>

                {authors.map((author, index) => (
                  <div key={index}>
                    <strong>{author.full_name}</strong>
                    <p>{author.email}</p>

                    <small>
                      {institutionName(author.institution)}
                    </small>
                  </div>
                ))}
              </div>

              <div className="m3-wizard-summary">
                <h3>Documents</h3>

                <p>Original : {originalFile?.name}</p>
                <p>Anonymisé : {anonymousFile?.name}</p>
              </div>

              <label className="m3-wizard-checkbox">
                <input
                  type="checkbox"
                  checked={confirmed}
                  disabled={submitting}
                  onChange={e =>
                    setConfirmed(e.target.checked)
                  }
                />

                Je confirme l’exactitude des informations.
              </label>

              <label className="m3-wizard-checkbox">
                <input
                  type="checkbox"
                  checked={anonymized}
                  disabled={submitting}
                  onChange={e =>
                    setAnonymized(e.target.checked)
                  }
                />

                Je confirme avoir anonymisé mon article.
              </label>
            </section>
          )}

          <footer className="m3-wizard-actions">
            <button
              type="button"
              className="m3-btn m3-btn-outline"
              disabled={step === 0 || submitting || analyzing}
              onClick={previousStep}
            >
              ← Précédent
            </button>

            {step < 3 ? (
              <button
                type="button"
                className="m3-btn m3-btn-primary"
                disabled={
                  submitting ||
                  analyzing ||
                  (step === 0 && abstractWordCount > 300) ||
                  (step === 2 && !canContinueAnonymity)
                }
                onClick={nextStep}
              >
                Continuer →
              </button>
            ) : (
              <button
                type="button"
                className="m3-btn m3-btn-primary"
                disabled={submitting}
                onClick={handleSubmit}
              >
                {submitting
                  ? 'Soumission en cours...'
                  : 'Soumettre la communication'}
              </button>
            )}
          </footer>
        </section>
      </main>
    </div>
  )
}
