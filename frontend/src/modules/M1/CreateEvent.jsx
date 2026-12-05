import { useEffect, useState } from "react";

import {
  CalendarPlus,
  Check,
  ArrowRight,
  ArrowLeft,
  Save,
  Send,
  Info,
  Plus,
  Trash2,
  BookOpen,
  CalendarDays,
  FileText
} from "lucide-react";

import { getEV01Config, getCalendarWarnings } from "./api";
import EventTypeSelector from "./EventTypeSelector";
import DocumentUpload from "./DocumentUpload";
import OverlapWarning from "./OverlapWarning";
import "./M1.css";

const eventTypeLabels = {
  NATIONAL_CONFERENCE: "Conférence nationale",
  INTL_CONFERENCE: "Conférence internationale",
  CONFERENCE: "Conférence",
  STUDY_DAY: "Journée d'étude",
  WORKSHOP: "Atelier",
  SEMINAR: "Séminaire",
  COLLOQUIUM: "Colloque",
  CONGRESS: "Congrès",
  OTHER: "Autre"
};

const calendarFields = [
  {
    name: "submissionStart",
    label: "Ouverture des soumissions"
  },
  {
    name: "submissionDeadline",
    label: "Clôture des soumissions"
  },
  {
    name: "reviewDeadline",
    label: "Fin des évaluations"
  },
  {
    name: "notificationDate",
    label: "Notification des auteurs"
  }
];

function CreateEvent({
  onAddEvent,
  onUpdateEvent,
  editingEvent,
  onCancel,
  onSaveDraft,
  saving,
  initialStep = 0,
  user
}) {

  const isEditing = Boolean(editingEvent);

  const [step, setStep] = useState(initialStep);
  const [message, setMessage] = useState("");
  const [savedDocuments, setSavedDocuments] = useState([]);

  const [form, setForm] = useState({

    title: editingEvent?.title || "",

    type:
      editingEvent?.eventType ||
      editingEvent?.type ||
      "",

    organizer:
      editingEvent?.organizer ||
      user?.full_name ||
      "",

    startDate: editingEvent?.startDate || "",
    endDate: editingEvent?.endDate || "",
    location: editingEvent?.location || "",
    objectives: editingEvent?.objectives || "",
    description: editingEvent?.description || "",
    budget: editingEvent?.budget ?? "",
    scope: editingEvent?.scope || "",
    format: editingEvent?.format || "IN_PERSON",
    budgetItems: (editingEvent?.budgetItems || []).map(item => ({
      ...item, localKey: crypto.randomUUID()
    })),

    themes: (editingEvent?.themes || []).map(theme => ({
      ...theme,
      localKey: crypto.randomUUID()
    })),

    hasCallForPapers: Boolean(
      editingEvent?.hasCallForPapers ||
      editingEvent?.submissionStart ||
      editingEvent?.submissionDeadline ||
      editingEvent?.reviewDeadline ||
      editingEvent?.notificationDate ||
      editingEvent?.submissionInstructions
    ),

    submissionStart:
      editingEvent?.submissionStart || "",

    submissionDeadline:
      editingEvent?.submissionDeadline || "",

    reviewDeadline:
      editingEvent?.reviewDeadline || "",

    notificationDate:
      editingEvent?.notificationDate || "",

    submissionInstructions:
      editingEvent?.submissionInstructions || ""

  });

  const [config, setConfig] = useState(null);
  const [configError, setConfigError] = useState("");
  const [retry, setRetry] = useState(0);
  const [calendar, setCalendar] = useState(null);
  const [calendarError, setCalendarError] = useState("");
  const [calendarLoading, setCalendarLoading] = useState(false);

  useEffect(() => {
    let active = true;
    setConfigError("");
    getEV01Config().then(data => {
      if (active) setConfig(data);
    }).catch(err => {
      if (active) setConfigError(err.message);
    });
    return () => { active = false; };
  }, [retry]);

  const policy = config?.event_types?.find(item =>
    item.is_active && item.event_type === form.type);
  const allowedScopes = policy?.allowed_scopes || [];
  const scope = allowedScopes.length === 1 ? allowedScopes[0] : form.scope;
  const institutionType = user?.institution_type;
  const validationRoute = !allowedScopes.includes(scope) ? [] : ({
    DEPARTMENT: ["N1", "N2"],
    LABORATORY: ["N4", "N2"],
    FACULTY: ["N2"],
    UNIVERSITY: ["N3"],
  }[institutionType] || []);
  if (validationRoute.length && institutionType !== "UNIVERSITY" && scope !== "LOCAL") {
    validationRoute.push("N3");
  }
  const firstLevel = validationRoute[0];
  const finalLevel = validationRoute[validationRoute.length - 1];
  const minimumDays = config?.submission_delays?.find(item =>
    item.scope === scope)?.minimum_days;
  const todayParts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Africa/Algiers", year: "numeric", month: "2-digit", day: "2-digit"
  }).formatToParts(new Date());
  const today = ["year", "month", "day"].map(key => todayParts.find(part => part.type === key).value).join("-");
  const remainingDays = form.startDate ? Math.round(
    (Date.parse(form.startDate) - Date.parse(today)) / 86400000
  ) : null;
  const delayError = minimumDays == null ? "Délai réglementaire non configuré." :
    remainingDays == null ? "Renseignez la date de début." :
    remainingDays < minimumDays ? `Délai insuffisant : ${remainingDays} jour(s), minimum ${minimumDays}.` : "";

  useEffect(() => {
    let active = true;
    setCalendar(null);
    setCalendarError("");
    setCalendarLoading(false);
    if (!form.startDate || !form.endDate || form.endDate < form.startDate) return;
    setCalendarLoading(true);
    const timer = setTimeout(() => {
      getCalendarWarnings(form.startDate, form.endDate).then(data => {
        if (active) setCalendar(data);
      }).catch(err => {
        if (active) setCalendarError(err.message);
      }).finally(() => {
        if (active) setCalendarLoading(false);
      });
    }, 250);
    return () => { active = false; clearTimeout(timer); };
  }, [form.startDate, form.endDate]);

  const budgetTotal = form.budgetItems.reduce((sum, item) => {
    const amount = Number(item.amount);
    return sum + (Number.isFinite(amount) ? Math.round(amount * 100) : 0);
  }, 0) / 100;

  function updateBudgetItem(key, field, value) {
    setForm(previous => ({ ...previous, budgetItems: previous.budgetItems.map(item =>
      item.localKey === key ? { ...item, [field]: value } : item) }));
    setMessage("");
  }

  function getBudgetError(requireComplete = false) {
    if (!form.budgetItems.length) return requireComplete ? "Ajoutez au moins un poste budgétaire (0 DA si aucun coût)." : "";
    const labels = new Set();
    for (const item of form.budgetItems) {
      const label = item.label.trim().toLowerCase();
      if (!label || label.length > 150) return "Renseignez chaque libellé (150 caractères maximum).";
      if (labels.has(label)) return "Les postes budgétaires doivent être différents.";
      labels.add(label);
      if (!/^\d{1,12}(\.\d{1,2})?$/.test(String(item.amount))) return "Montant invalide : deux décimales maximum.";
    }
    return budgetTotal > 999999999999.99 ? "Budget total trop élevé." : "";
  }

  const steps = [
    "Informations",
    "Organisation",
    "Objectifs",
    "Confirmation"
  ];

  // ==========================================
  // MODIFICATION DES CHAMPS
  // ==========================================

  function handleChange(e) {

    const { name, value, type, checked } = e.target;

    setForm(previous => ({
      ...previous,
      [name]: type === "checkbox" ? checked : value
    }));

    setMessage("");

  }

  // ==========================================
  // GESTION DES THEMATIQUES
  // ==========================================

  function addTheme() {

    setForm(previous => ({
      ...previous,
      themes: [
        ...previous.themes,
        {
          localKey: crypto.randomUUID(),
          name: "",
          description: ""
        }
      ]
    }));

    setMessage("");

  }

  function updateTheme(localKey, field, value) {

    setForm(previous => ({
      ...previous,

      themes: previous.themes.map(theme =>
        theme.localKey === localKey
          ? { ...theme, [field]: value }
          : theme
      )
    }));

    setMessage("");

  }

  function removeTheme(localKey) {

    setForm(previous => ({
      ...previous,

      themes: previous.themes.filter(
        theme => theme.localKey !== localKey
      )
    }));

    setMessage("");

  }

  function getThemesError() {

    const names = form.themes.map(
      theme => theme.name.trim().toLowerCase()
    );

    if (names.some(name => !name)) {

      return "Renseignez le nom de chaque thématique ou supprimez les lignes vides.";

    }

    if (new Set(names).size !== names.length) {

      return "Les thématiques doivent être différentes.";

    }

    return "";

  }

  // ==========================================
  // VALIDATION DU CALENDRIER
  // ==========================================

  function getCalendarError(requireComplete = false) {

    if (!form.hasCallForPapers) return "";

    const dates = calendarFields.map(
      field => form[field.name]
    );

    if (requireComplete && form.themes.length === 0) {

      return "Ajoutez au moins une thématique pour ouvrir un appel à communications.";

    }

    if (
      requireComplete &&
      dates.some(date => !date)
    ) {

      return "Complétez toutes les dates de l'appel à communications.";

    }

    const filledDates = dates.filter(Boolean);

    for (let i = 1; i < filledDates.length; i++) {

      if (filledDates[i] < filledDates[i - 1]) {

        return "Les dates de l'appel à communications doivent respecter l'ordre chronologique.";

      }

    }

    if (
      form.submissionStart &&
      form.submissionDeadline &&
      form.submissionDeadline < form.submissionStart
    ) {

      return "La clôture doit être postérieure ou égale à l'ouverture.";

    }

    if (
      form.startDate &&
      filledDates.some(date => date >= form.startDate)
    ) {

      return "Toutes les dates de l'appel doivent précéder le début de la manifestation.";

    }

    if (
      requireComplete &&
      !form.submissionInstructions.trim()
    ) {

      return "Renseignez les instructions destinées aux auteurs.";

    }

    return "";

  }

  // ==========================================
  // VALIDATION DU BUDGET
  // ==========================================

  function validBudget() {

    return !getBudgetError(true);

  }

  // ==========================================
  // VALIDATION DES ETAPES
  // ==========================================

  function isValid(currentStep = step) {

    if (currentStep === 0) {

      return Boolean(
        form.title.trim() &&
        form.title.trim().length <= 255 &&
        policy && allowedScopes.includes(scope) &&
        config?.formats?.some(item => item.value === form.format)
      );

    }

    if (currentStep === 1) {

      return Boolean(
        form.startDate &&
        form.endDate &&
        form.endDate >= form.startDate &&
        form.location.trim() &&
        form.location.trim().length <= 255
      );

    }

    if (currentStep === 2) {

      return Boolean(
        form.objectives.trim() &&
        validBudget() &&
        !getThemesError() &&
        !getCalendarError(true)
      );

    }

    return true;

  }

  // ==========================================
  // PREPARATION DES DONNEES
  // ==========================================

  function buildEvent() {

    return {

      ...editingEvent,
      ...form,

      id: editingEvent?.id,

      title: form.title.trim(),
      location: form.location.trim(),
      objectives: form.objectives.trim(),
      description: form.description.trim(),

      scope,
      budget: form.budgetItems.length || editingEvent?.budgetItems?.length ? budgetTotal : Number(form.budget || 0),
      budgetItems: form.budgetItems.length || editingEvent?.budgetItems?.length ? form.budgetItems.map(({ label, amount }) => ({ label: label.trim(), amount })) : undefined,

      themes: form.themes.map(theme => ({

        ...(theme.id ? { id: theme.id } : {}),

        name: theme.name.trim(),

        description: theme.description.trim()

      })),

      submissionStart:
        form.hasCallForPapers
          ? form.submissionStart
          : "",

      submissionDeadline:
        form.hasCallForPapers
          ? form.submissionDeadline
          : "",

      reviewDeadline:
        form.hasCallForPapers
          ? form.reviewDeadline
          : "",

      notificationDate:
        form.hasCallForPapers
          ? form.notificationDate
          : "",

      submissionInstructions:
        form.hasCallForPapers
          ? form.submissionInstructions.trim()
          : "",

      documents: []

    };

  }

  // ==========================================
  // SAUVEGARDE DU BROUILLON
  // ==========================================

  async function saveDraft() {

    if (saving) return;

    if (!isValid(0)) {

      setStep(0);

      setMessage(
        "Le titre et le type sont obligatoires pour enregistrer un brouillon."
      );

      return;

    }

    if (
      form.startDate &&
      form.endDate &&
      form.endDate < form.startDate
    ) {

      setStep(1);
      setMessage("Veuillez corriger les dates.");

      return;

    }

    if (
      getBudgetError(false)
    ) {

      setStep(2);
      setMessage(getBudgetError(false));

      return;

    }

    const scientificError =
      getThemesError() ||
      getCalendarError(false);

    if (scientificError) {

      setStep(2);
      setMessage(scientificError);

      return;

    }

    setMessage("");

    await onSaveDraft(buildEvent());

  }

  // ==========================================
  // SOUMISSION AU PREMIER NIVEAU
  // ==========================================

  async function submitEvent() {

    if (saving) return;

    for (let i = 0; i < 3; i++) {

      if (!isValid(i)) {

        setStep(i);

        setMessage(
          i === 2
            ? getThemesError() ||
              getCalendarError(true) ||
              getBudgetError(true) ||
              "Complétez les objectifs et le budget."
            : "Veuillez compléter les informations obligatoires."
        );

        return;

      }

    }

    setMessage("");

    if (delayError) {
      setStep(1);
      setMessage(delayError);
      return;
    }
    if (!editingEvent?.id || savedDocuments.length === 0) {
      setStep(3);
      setMessage("Enregistrez le brouillon et ajoutez au moins un document avant la soumission.");
      return;
    }

    const event = buildEvent();

    if (isEditing) {

      await onUpdateEvent(event);

    } else {

      await onAddEvent(event);

    }

  }

  // ==========================================
  // SCORE DE COMPLETUDE
  // ==========================================

  const completionChecks = [
    Boolean(form.title.trim() && form.title.trim().length <= 255),
    Boolean(policy && allowedScopes.includes(scope)),
    Boolean(config?.formats?.some(item => item.value === form.format)),
    !delayError,
    Boolean(form.startDate),
    Boolean(
      form.endDate &&
      form.startDate &&
      form.endDate >= form.startDate
    ),
    Boolean(form.location.trim() && form.location.trim().length <= 255),
    Boolean(form.objectives.trim()),
    validBudget(),
    savedDocuments.length > 0
  ];

  if (form.hasCallForPapers) {

    completionChecks.push(
      form.themes.length > 0 && !getThemesError(),
      ...calendarFields.map(field =>
        Boolean(form[field.name])
      ),
      Boolean(form.submissionInstructions.trim()),
      !getCalendarError(false)
    );

  } else if (form.themes.length > 0) {

    completionChecks.push(!getThemesError());

  }

  const completion = Math.round(
    completionChecks.filter(Boolean).length /
    completionChecks.length * 100
  );

  // ==========================================
  // INTERFACE
  // ==========================================

  return (

    <section className="m1-create-event">

      <div className="m1-create-title">

        <CalendarPlus size={30} />

        <div>

          <h2>

            {isEditing
              ? editingEvent.status?.startsWith("Refusé")
                ? "Correction de la manifestation"
                : "Modifier la manifestation"
              : "Nouvelle manifestation scientifique"}

          </h2>

          <p>
            Complétez votre dossier étape par étape.
          </p>

        </div>

      </div>

      {/* SCORE DE COMPLETUDE */}

      <div className="m1-creation-progress">

        <div className="m1-creation-progress-header">

          <span>Complétude de votre dossier</span>

          <strong>{completion} %</strong>

        </div>

        <div
          className="m1-creation-progress-track"
          role="progressbar"
          aria-label="Complétude du dossier"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={completion}
        >

          <div
            className="m1-creation-progress-fill"
            style={{ width: `${completion}%` }}
          />

        </div>

        <small>
          Complétez les informations nécessaires
          avant de transmettre votre dossier.
        </small>

      </div>

      {/* MOTIF DU REFUS */}

      {isEditing &&
        editingEvent.status?.startsWith("Refusé") && (

        <div className="m1-correction-alert">

          <h3>Dossier à corriger</h3>

          <p>
            <strong>Statut précédent :</strong>
            {" "}{editingEvent.status}
          </p>

          <p>
            <strong>Motif du refus :</strong>
            {" "}
            {editingEvent.reason || "Non renseigné"}
          </p>

          <p>
            Effectuez les corrections avant de
            soumettre à nouveau votre dossier.
          </p>

        </div>

      )}

      {/* ETAPES */}

      <div className="m1-form-steps">

        {steps.map((item, index) => (

          <div
            key={item}
            className={`m1-form-step ${
              index === step ? "active" : ""
            } ${
              index < step ? "completed" : ""
            }`}
          >

            <div className="m1-form-circle">

              {index < step
                ? <Check size={20} />
                : index + 1}

            </div>

            <span>{item}</span>

          </div>

        ))}

      </div>

      <form onSubmit={e => e.preventDefault()}>

        <fieldset
          disabled={saving}
          style={{
            border: 0,
            padding: 0,
            margin: 0,
            minWidth: 0
          }}
        >

          {/* ETAPE 1 : INFORMATIONS */}

          {step === 0 && (

            <div className="m1-form-body">

              <h3>Informations générales</h3>

              <label htmlFor="event-title">
                Titre de la manifestation *
              </label>

              <input
                id="event-title"
                name="title"
                value={form.title}
                onChange={handleChange}
                maxLength={255}
                placeholder="Ex : Conférence internationale sur l'IA"
              />

              <EventTypeSelector
                value={form.type}
                scope={scope}
                onScopeChange={value => setForm(previous => ({ ...previous, scope: value }))}
                disabled={saving}
                onChange={value => {

                  setForm(previous => ({
                    ...previous,
                    type: value
                  }));

                  setMessage("");

                }}
              />

              {configError && <div role="alert" className="m1-form-error">{configError} <button type="button" onClick={() => setRetry(n => n + 1)}>Réessayer</button></div>}
              <label htmlFor="event-format">Format *</label>
              <select id="event-format" name="format" value={form.format} onChange={handleChange}>
                {(config?.formats || []).map(item => <option key={item.value} value={item.value}>{item.label}</option>)}
              </select>
              <label htmlFor="event-description">
                Description de la manifestation
              </label>

              <textarea
                id="event-description"
                name="description"
                value={form.description}
                onChange={handleChange}
                rows={4}
                placeholder="Présentez votre manifestation scientifique..."
              />

            </div>

          )}

          {/* ETAPE 2 : ORGANISATION */}

          {step === 1 && (

            <div className="m1-form-body">

              <h3>Organisation et planification</h3>

              <label htmlFor="event-organizer">
                Organisateur *
              </label>

              <input
                id="event-organizer"
                name="organizer"
                value={form.organizer}
                readOnly
              />

              <label htmlFor="event-institution">
                Établissement
              </label>

              <input
                id="event-institution"
                value={
                  editingEvent?.institution ||
                  user?.institution ||
                  ""
                }
                readOnly
              />

              <div className="m1-form-grid">

                <div>

                  <label htmlFor="event-start">
                    Date de début *
                  </label>

                  <input
                    id="event-start"
                    type="date"
                    name="startDate"
                    value={form.startDate}
                    onChange={handleChange}
                  />

                </div>

                <div>

                  <label htmlFor="event-end">
                    Date de fin *
                  </label>

                  <input
                    id="event-end"
                    type="date"
                    name="endDate"
                    min={form.startDate}
                    value={form.endDate}
                    onChange={handleChange}
                  />

                </div>

              </div>

              {form.startDate &&
                form.endDate &&
                form.endDate < form.startDate && (

                <p className="m1-form-error">
                  La date de fin ne peut pas être
                  antérieure à la date de début.
                </p>

              )}

              <OverlapWarning
                scope={scope}
                startDate={form.startDate}
                endDate={form.endDate}
                eventId={editingEvent?.id}
                planning={{ minimumDays, remainingDays, delayError, calendar, calendarLoading, calendarError }}
              />
              <label htmlFor="event-location">
                Lieu *
              </label>

              <input
                id="event-location"
                name="location"
                value={form.location}
                onChange={handleChange}
                maxLength={255}
                placeholder="Université, salle, auditorium..."
              />

            </div>

          )}

          {/* ETAPE 3 : OBJECTIFS */}

          {step === 2 && (

            <div className="m1-form-body">

              <h3>Objectifs scientifiques</h3>

              <div className="m1-objectives-info">

                <Info size={20} />

                <span>
                  Présentez les objectifs scientifiques
                  et les résultats attendus.
                </span>

              </div>

              <label htmlFor="event-objectives">
                Description des objectifs *
              </label>

              <textarea
                id="event-objectives"
                name="objectives"
                value={form.objectives}
                onChange={handleChange}
                rows={6}
                placeholder="Décrivez les objectifs scientifiques..."
              />

              {!form.objectives.trim() && (

                <p className="m1-form-error">
                  Les objectifs scientifiques
                  sont obligatoires.
                </p>

              )}

              <div className="m1-scientific-section">
                <h3>Budget prévisionnel par poste</h3>
                {!form.budgetItems.length && !editingEvent?.budgetItems?.length && Number(form.budget) > 0 && <p>Ancien budget : {form.budget} DA. Répartissez ce montant par poste.</p>}
                {form.budgetItems.map((item, index) => <div className="m1-scientific-theme-card" key={item.localKey}>
                  <div className="m1-scientific-theme-top"><strong>Poste {index + 1}</strong><button type="button" className="m1-theme-remove" aria-label={`Supprimer le poste ${index + 1}`} onClick={() => setForm(previous => ({ ...previous, budgetItems: previous.budgetItems.filter(row => row.localKey !== item.localKey) }))}><Trash2 size={18} /></button></div>
                  <label htmlFor={`budget-label-${item.localKey}`}>Libellé *</label>
                  <input id={`budget-label-${item.localKey}`} maxLength={150} value={item.label} onChange={e => updateBudgetItem(item.localKey, "label", e.target.value)} placeholder="Ex : Restauration" />
                  <label htmlFor={`budget-amount-${item.localKey}`}>Montant (DA) *</label>
                  <input id={`budget-amount-${item.localKey}`} type="number" min="0" max="999999999999.99" step="0.01" value={item.amount} onChange={e => updateBudgetItem(item.localKey, "amount", e.target.value)} />
                </div>)}
                <button type="button" className="m1-add-theme-btn" onClick={() => setForm(previous => ({ ...previous, budgetItems: [...previous.budgetItems, { localKey: crypto.randomUUID(), label: "", amount: "" }] }))}><Plus size={19} /> Ajouter un poste</button>
                {getBudgetError(false) && <p className="m1-form-error">{getBudgetError(false)}</p>}
                <div className="m1-objectives-info"><Info size={20} /><strong>Total : {budgetTotal.toLocaleString("fr-FR", { maximumFractionDigits: 2 })} DA</strong></div>
              </div>

              {/* THEMATIQUES SCIENTIFIQUES */}

              <div className="m1-scientific-section">

                <div className="m1-scientific-heading">

                  <BookOpen size={24} />

                  <div>

                    <h3>Thématiques scientifiques</h3>

                    <p>
                      Définissez les axes scientifiques
                      de votre manifestation.
                    </p>

                  </div>

                </div>

                <div className="m1-objectives-info">

                  <Info size={20} />

                  <span>
                    Les thématiques seront visibles
                    sur la page publique et pourront
                    servir à classifier les articles.
                  </span>

                </div>

                {form.themes.length === 0 && (

                  <div className="m1-themes-empty">

                    <BookOpen size={32} />

                    <p>
                      Aucune thématique ajoutée.
                    </p>

                  </div>

                )}

                {form.themes.map((theme, index) => (

                  <div
                    className="m1-scientific-theme-card"
                    key={theme.localKey}
                  >

                    <div className="m1-scientific-theme-top">

                      <strong>
                        Thématique {index + 1}
                      </strong>

                      <button
                        type="button"
                        className="m1-theme-remove"
                        onClick={() =>
                          removeTheme(theme.localKey)
                        }
                        aria-label={
                          `Supprimer la thématique ${index + 1}`
                        }
                      >

                        <Trash2 size={18} />

                      </button>

                    </div>

                    <label
                      htmlFor={`theme-name-${theme.localKey}`}
                    >
                      Nom de la thématique *
                    </label>

                    <input
                      id={`theme-name-${theme.localKey}`}
                      value={theme.name}
                      onChange={e =>
                        updateTheme(
                          theme.localKey,
                          "name",
                          e.target.value
                        )
                      }
                      maxLength={255}
                      placeholder="Ex : Intelligence artificielle"
                    />

                    <label
                      htmlFor={`theme-description-${theme.localKey}`}
                    >
                      Description
                    </label>

                    <textarea
                      id={`theme-description-${theme.localKey}`}
                      value={theme.description}
                      onChange={e =>
                        updateTheme(
                          theme.localKey,
                          "description",
                          e.target.value
                        )
                      }
                      rows={3}
                      placeholder="Décrivez cet axe scientifique..."
                    />

                  </div>

                ))}

                {getThemesError() && (

                  <p className="m1-form-error">
                    {getThemesError()}
                  </p>

                )}

                <button
                  type="button"
                  className="m1-add-theme-btn"
                  onClick={addTheme}
                >

                  <Plus size={19} />
                  Ajouter une thématique

                </button>

                <small>
                  {form.themes.length} thématique(s)
                  ajoutée(s)
                </small>

              </div>

              {/* APPEL A COMMUNICATIONS */}

              <div className="m1-scientific-section">

                <div className="m1-scientific-heading">

                  <FileText size={24} />

                  <div>

                    <h3>Appel à communications</h3>

                    <p>
                      Configurez les soumissions
                      et les évaluations scientifiques.
                    </p>

                  </div>

                </div>

                <label className="m1-call-toggle">

                  <input
                    type="checkbox"
                    name="hasCallForPapers"
                    checked={form.hasCallForPapers}
                    onChange={handleChange}
                  />

                  <span>

                    <strong>
                      Activer un appel à communications
                    </strong>

                    <small>
                      Permettre aux chercheurs de
                      soumettre leurs articles.
                    </small>

                  </span>

                </label>

                {!form.hasCallForPapers && (

                  <div className="m1-objectives-info">

                    <Info size={20} />

                    <span>
                      Cette manifestation ne prévoit
                      pas d'appel à communications.
                      Les dates et instructions ne
                      seront pas enregistrées.
                    </span>

                  </div>

                )}

                {form.hasCallForPapers && (

                  <div className="m1-call-content">

                    <div className="m1-scientific-heading">

                      <CalendarDays size={22} />

                      <h3>Dates importantes</h3>

                    </div>

                    <div className="m1-form-grid">

                      {calendarFields.map(
                        (field, index) => (

                        <div key={field.name}>

                          <label htmlFor={field.name}>
                            {field.label} *
                          </label>

                          <input
                            id={field.name}
                            type="date"
                            name={field.name}
                            value={form[field.name]}
                            min={
                              index > 0
                                ? form[
                                    calendarFields[index - 1].name
                                  ] || undefined
                                : undefined
                            }
                            onChange={handleChange}
                          />

                        </div>

                      ))}

                    </div>

                    <label htmlFor="submissionInstructions">
                      Instructions aux auteurs *
                    </label>

                    <textarea
                      id="submissionInstructions"
                      name="submissionInstructions"
                      value={form.submissionInstructions}
                      onChange={handleChange}
                      rows={5}
                      placeholder="Format des articles, nombre de pages, langues acceptées, consignes..."
                    />

                    {getCalendarError(true) && (

                      <p className="m1-form-error">
                        {getCalendarError(true)}
                      </p>

                    )}

                    {!getCalendarError(true) && (

                      <div className="m1-objectives-info">

                        <Check size={20} />

                        <span>
                          Calendrier complet et cohérent.
                        </span>

                      </div>

                    )}

                    <div className="m1-objectives-info">

                      <Info size={20} />

                      <span>
                        Les soumissions publiques seront
                        accessibles après la validation finale,
                        pendant la période prévue.
                      </span>

                    </div>

                  </div>

                )}

              </div>

            </div>

          )}

          {/* ETAPE 4 : CONFIRMATION */}

          {step === 3 && (

            <div className="m1-form-body">

              <h3>Vérification du dossier</h3>

              <div className="m1-form-summary">

                <p>
                  <strong>Titre :</strong>
                  {" "}{form.title}
                </p>

                <p>
                  <strong>Type :</strong>
                  {" "}
                  {policy?.label || eventTypeLabels[form.type] ||
                    form.type}
                </p>

                <p>
                  <strong>Portée :</strong> {config?.scopes?.find(item => item.value === scope)?.label || scope}
                </p>
                <p><strong>Format :</strong> {config?.formats?.find(item => item.value === form.format)?.label || form.format}</p>
                <p>
                  <strong>Organisateur :</strong>
                  {" "}{form.organizer}
                </p>

                <p>
                  <strong>Établissement :</strong>
                  {" "}
                  {editingEvent?.institution ||
                    user?.institution ||
                    "Non renseigné"}
                </p>

                <p>
                  <strong>Date de début :</strong>
                  {" "}{form.startDate}
                </p>

                <p>
                  <strong>Date de fin :</strong>
                  {" "}{form.endDate}
                </p>

                <p>
                  <strong>Lieu :</strong>
                  {" "}{form.location}
                </p>

                <p>
                  <strong>Description :</strong>
                  {" "}
                  {form.description || "Non renseignée"}
                </p>

                <p>
                  <strong>Objectifs :</strong>
                  {" "}{form.objectives}
                </p>

                <p>
                  <strong>Budget demandé :</strong>
                  {" "}
                  {budgetTotal
                    .toLocaleString("fr-FR", {
                      maximumFractionDigits: 2
                    })} DA
                </p>

              </div>

              <div className="m1-scientific-section"><h3>Postes budgétaires</h3>{form.budgetItems.map(item => <p key={item.localKey}>{item.label} : {item.amount} DA</p>)}</div>
              <OverlapWarning
                scope={scope}
                startDate={form.startDate}
                endDate={form.endDate}
                eventId={editingEvent?.id}
                planning={{ minimumDays, remainingDays, delayError, calendar, calendarLoading, calendarError }}
              />
              {/* RECAPITULATIF DES THEMATIQUES */}

              <div className="m1-scientific-section">

                <div className="m1-scientific-heading">

                  <BookOpen size={22} />

                  <h3>
                    Thématiques scientifiques
                    {" "}({form.themes.length})
                  </h3>

                </div>

                {form.themes.length > 0
                  ? form.themes.map((theme, index) => (

                    <div
                      className="m1-scientific-theme-card"
                      key={theme.localKey}
                    >

                      <strong>
                        {index + 1}. {theme.name}
                      </strong>

                      {theme.description && (
                        <p>{theme.description}</p>
                      )}

                    </div>

                  ))
                  : <p>Aucune thématique renseignée.</p>}

              </div>

              {/* RECAPITULATIF DU CALENDRIER */}

              <div className="m1-scientific-section">

                <div className="m1-scientific-heading">

                  <CalendarDays size={22} />

                  <h3>Appel à communications</h3>

                </div>

                {form.hasCallForPapers ? (

                  <div className="m1-form-summary">

                    {calendarFields.map(field => (

                      <p key={field.name}>

                        <strong>{field.label} :</strong>

                        {" "}{form[field.name]}

                      </p>

                    ))}

                    <p>

                      <strong>
                        Instructions aux auteurs :
                      </strong>

                      {" "}{form.submissionInstructions}

                    </p>

                  </div>

                ) : (

                  <p>
                    Aucun appel à communications prévu.
                  </p>

                )}

              </div>

              {!editingEvent?.id && (
                <div className="m1-objectives-info">
                  <Info size={20} />
                  <span>Enregistrez le brouillon pour accéder à l’ajout des documents et soumettre le dossier.</span>
                </div>
              )}
              <DocumentUpload
                eventId={editingEvent?.id}
                onDocumentsChange={setSavedDocuments}
              />

              <div className="m1-submit-info">

                <strong>Soumission du dossier</strong>

                <p>
                  {firstLevel ? `Circuit prévu : ${validationRoute.join(" → ")}. Votre dossier sera transmis au niveau ${firstLevel}.` : "Circuit à confirmer par le serveur selon votre institution."}
                </p>

                <small>
                  {finalLevel ? `La publication sera possible après validation ${finalLevel}.` : "La publication nécessite la validation finale."}
                </small>

              </div>

            </div>

          )}

          {/* MESSAGES */}

          {message && (

            <div
              className="m1-form-message"
              role="alert"
            >
              {message}
            </div>

          )}

          {/* BOUTONS */}

          <div className="m1-form-actions">

            {step > 0 && (

              <button
                type="button"
                className="m1-secondary-btn"
                onClick={() => {

                  setStep(previous => previous - 1);
                  setMessage("");

                }}
              >

                <ArrowLeft size={18} />
                Précédent

              </button>

            )}

            <button
              type="button"
              className="m1-secondary-btn"
              onClick={onCancel}
            >
              Annuler
            </button>

            <button
              type="button"
              className="m1-secondary-btn"
              onClick={saveDraft}
              disabled={saving}
            >

              <Save size={18} />

              {saving
                ? "Enregistrement..."
                : "Enregistrer le brouillon"}

            </button>

            {step < 3 ? (

              <button
                type="button"
                className="m1-create-btn"
                disabled={!isValid() || saving}
                onClick={() => {

                  setStep(previous => previous + 1);
                  setMessage("");

                }}
              >

                Suivant
                <ArrowRight size={18} />

              </button>

            ) : (

              <button
                type="button"
                className="m1-create-btn"
                onClick={editingEvent?.id ? submitEvent : saveDraft}
                disabled={saving || (Boolean(editingEvent?.id) && savedDocuments.length === 0)}
              >

                <Send size={18} />

                {!editingEvent?.id ? "Enregistrer pour ajouter les documents" : saving
                  ? "Transmission..."
                  : isEditing &&
                    editingEvent.status?.startsWith("Refusé")
                    ? "Soumettre à nouveau"
                    : firstLevel ? `Soumettre à ${firstLevel}` : "Soumettre le dossier"}

              </button>

            )}

          </div>

        </fieldset>

      </form>

    </section>

  );

}

export default CreateEvent;