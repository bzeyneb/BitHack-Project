import {
  BudgetLines,
  CalendarWarnings,
  FormatAndEntity,
  RoomSelect,
  
} from "./ProposalFields";

import { useState, useEffect } from "react";

import {
  CalendarPlus,
  Check,
  ArrowRight,
  ArrowLeft,
  Save,
  Send,
  UploadCloud,
  FileText,
  Trash2,
  Info
} from "lucide-react";

import "./M1.css";

function CreateEvent({
  onAddEvent,
  onUpdateEvent,
  editingEvent,
  onCancel, onSaveDraft, saving, user
}) {

  const isEditing = Boolean(editingEvent);
  // Etape actuelle
  const [step, setStep] = useState(0);

  // Informations du formulaire
  const [form, setForm] = useState({

  title: editingEvent?.title || "",

  type: editingEvent?.eventType || editingEvent?.type || "",

  organizer: editingEvent?.organizer || user?.full_name || "",

  startDate: editingEvent?.startDate || "",

  endDate: editingEvent?.endDate || "",

  location: editingEvent?.location || "",

  objectives: editingEvent?.objectives || "",
  description: editingEvent?.description || "",

  budget: editingEvent?.budget ?? "",
  format: editingEvent?.format || "ONSITE",
  entity: "",
  room: editingEvent?.room || "",
  budgetLines: editingEvent?.budgetLines || []

});

  // Prévalidation dynamique RG-03 / RG-14 selon les dates et le type.
  const proposalOptions = useProposalOptions(
    form.startDate,
    form.endDate,
    form.type
  );

  // Documents sélectionnés
  // Liste fixe gérée par le rectorat (RG-02)
  const [eventTypes, setEventTypes] = useState([]);

  useEffect(() => {
    let active = true;
    fetch("/api/m1/event-types/")
      .then((response) => (response.ok ? response.json() : []))
      .then((data) => active && setEventTypes(data))
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  const [documents, setDocuments] = useState([]);

  const [message, setMessage] = useState("");

  const [fileError, setFileError] = useState("");

  const steps = [
    "Informations",
    "Organisation",
    "Objectifs",
    "Confirmation"
  ];

  // Modifier les champs
  function handleChange(e) {

    setForm(previous => ({
      ...previous,
      [e.target.name]: e.target.value
    }));

    setMessage("");
  }

  // Validation des étapes
  function isValid(currentStep = step) {
    // Étape 1 : informations générales
    if (currentStep === 0) {
      return Boolean(form.title.trim() && form.type);
    }

    // Étape 2 : organisation et prévalidation RG-14
    
if (currentStep === 1) {
  const datesValid = Boolean(
    form.startDate &&
    form.endDate &&
    form.endDate >= form.startDate
  );

  const locationValid = Boolean(
    form.location.trim()
  );

  const deadlineValid =
    !proposalOptions.loading &&
    !proposalOptions.error &&
    proposalOptions.deadline?.valid === true;

  return Boolean(
    datesValid &&
    locationValid &&
    deadlineValid
  );
}


    // Étape 3 : objectifs, documents et budget
    if (currentStep === 2) {
      return Boolean(
        (
          form.objectives.trim() ||
          documents.length > 0 ||
          editingEvent?.documents?.length > 0
        ) &&
        form.budget !== "" &&
        Number.isFinite(Number(form.budget)) &&
        Number(form.budget) >= 0
      );
    }

    return true;
  }

  // Ajouter des documents
  function addDocuments(files) {

    setFileError("");

    const selectedFiles = Array.from(files);

    const validFiles = [];

    const errors = [];

    for (const file of selectedFiles) {

      const extension = file.name
        .split(".")
        .pop()
        .toLowerCase();

      // Vérification du format
      if (!["pdf", "doc", "docx"].includes(extension)) {

        errors.push(
          file.name + " : format non autorisé."
        );

        continue;
      }

      // Vérification de la taille
      if (file.size > 10 * 1024 * 1024) {

        errors.push(
          file.name + " : dépasse 10 Mo."
        );

        continue;
      }

      if (file.size === 0) {

        errors.push(
          file.name + " : fichier vide."
        );

        continue;
      }

      validFiles.push(file);
    }

    if (errors.length > 0) {
      setFileError(errors.join(" "));
    }

    // Eviter les doublons
    setDocuments(previous => {

      const result = [...previous];

      for (const file of validFiles) {

        const exists = result.some(
          item =>
            item.name === file.name &&
            item.size === file.size &&
            item.lastModified === file.lastModified
        );

        if (!exists) {
          result.push(file);
        }
      }

      return result;
    });
  }

  // Supprimer un document
  function removeDocument(index) {

    setDocuments(previous =>
      previous.filter((file, i) => i !== index)
    );

    setFileError("");
  }

  // Sauvegarder un brouillon
  async function saveDraft() {
    if (!form.title.trim() || !form.type) { setMessage("Titre et type requis pour sauvegarder."); return; }
    await onSaveDraft({...form, id: editingEvent?.id, documents});
  }

  // Restaurer un brouillon
  function loadDraft() {

    try {

      const draft = localStorage.getItem("m1-draft");

      if (draft) {

        setForm(JSON.parse(draft));

        setDocuments([]);

        setStep(0);

        setMessage(
          "Brouillon restauré. Sélectionnez à nouveau vos documents si nécessaire."
        );

      } else {

        setMessage(
          "Aucun brouillon enregistré."
        );
      }

    } catch {

      setMessage(
        "Impossible de restaurer le brouillon."
      );
    }
  }

  // Soumettre une manifestation
  function submitEvent() {

    // Vérification complète du formulaire
    for (let i = 0; i < 3; i++) {

      if (!isValid(i)) {

        setStep(i);

        setMessage(
          "Veuillez compléter les informations obligatoires."
        );

        return;
      }
    }

    const newEvent = {

      ...editingEvent,
      ...form,

      id: isEditing ? editingEvent.id : Date.now(),

      budget: Number(form.budget),

      approvedBudget: null,

      status: "En attente N2",

      progress: 1,

      reason: "",

      submittedAt: new Date().toISOString(),

      // Les fichiers choisis ; ils sont envoyes apres l'enregistrement.
      documents,

      refusalHistory: [
        ...(editingEvent?.refusalHistory || []),
        ...(editingEvent?.status?.startsWith("Refusé")
          ? [{
              status: editingEvent.status,
              reason: editingEvent.reason,
              recordedAt: new Date().toISOString()
            }]
          : [])
      ]
    };

    if (isEditing) {
      onUpdateEvent(newEvent);
    } else {
      onAddEvent(newEvent);

    }
  }

  return (
    <section className="m1-create-event">

      {/* TITRE */}

      <div className="m1-create-title">

        <CalendarPlus size={30} />

        <div>

          <h2>{isEditing ? "Correction de la manifestation" : "Nouvelle manifestation scientifique"}</h2>

          <p>
            Complétez votre dossier étape par étape.
          </p>

        </div>

      </div>

      {isEditing && editingEvent.status?.startsWith("Refusé") && (
        <div className="m1-correction-alert">
          <h3>Dossier à corriger</h3>
          <p><strong>Statut précédent :</strong> {editingEvent.status}</p>
          <p><strong>Motif du refus :</strong> {editingEvent.reason || "Non renseigné"}</p>
          <p>Effectuez les corrections avant de soumettre à nouveau votre dossier.</p>
        </div>
      )}

      {/* INDICATEUR DES ETAPES */}

      <div className="m1-form-steps">

        {steps.map((item, index) => (

          <div
            key={index}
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

        {/* ETAPE 1 : INFORMATIONS */}

        {step === 0 && (

          <div className="m1-form-body">

            <h3>Informations générales</h3>

            <label>
              Titre de la manifestation *
            </label>

            <input
              name="title"
              value={form.title}
              onChange={handleChange}
              placeholder="Ex : Conférence internationale sur l'IA"
            />

            <label>
              Type de manifestation *
            </label>

            <select
              name="type"
              value={form.type}
              onChange={handleChange}
            >

              <option value="">
                Choisir un type
              </option>

              {eventTypes.map((item) => (
                <option key={item.code} value={item.code}>
                {item.label} (dépôt {item.min_days} j avant)
                </option>
              ))}

            </select>

            <FormatAndEntity
              form={form}
              setForm={setForm}
              options={proposalOptions}
            />

          </div>

        )}

        {/* ETAPE 2 : ORGANISATION */}

        {step === 1 && (

          <div className="m1-form-body">

            <h3>Organisation et planification</h3>

            <label>Organisateur *</label>

            <input
              name="organizer"
              value={form.organizer}
              onChange={handleChange}
              readOnly
              placeholder="Compte connecté"
            />

            <div className="m1-form-grid">

              <div>

                <label>Date de début *</label>

                <input
                  type="date"
                  name="startDate"
                  value={form.startDate}
                  onChange={handleChange}
                />

              </div>

              <div>

                <label>Date de fin *</label>

                <input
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

            <RoomSelect form={form} setForm={setForm} />

            <CalendarWarnings
              form={form}
              options={proposalOptions}
            />

            <label>Lieu *</label>

            <input
              name="location"
              value={form.location}
              onChange={handleChange}
              placeholder="Université, salle, auditorium..."
            />

          </div>

        )}

        {/* ETAPE 3 : OBJECTIFS ET DOCUMENTS */}

        {step === 2 && (

          <div className="m1-form-body">

            <h3>Objectifs scientifiques</h3>

            <div className="m1-objectives-info">

              <Info size={20} />

              <span>

                Décrivez vos objectifs ou joignez
                un document scientifique détaillé.

                Vous pouvez également faire les deux.

              </span>

            </div>

            <label>Description des objectifs</label>

            <textarea
              name="objectives"
              value={form.objectives}
              onChange={handleChange}
              rows={6}
              placeholder="Décrivez le contexte scientifique, les objectifs et les résultats attendus..."
            />

            {isEditing && editingEvent.documents?.length > 0 && (
              <div className="m1-objectives-info">
                <Info size={20} />
                <span>Documents déjà enregistrés : {editingEvent.documents.map(d => d.name).join(", ")}. Un fichier du même nom remplace l'ancien.</span>
              </div>
            )}

            {/* DEPOT DE DOCUMENTS */}

            <label>Documents scientifiques</label>

            <label
              className="m1-upload-zone"

              onDragOver={e => e.preventDefault()}

              onDrop={e => {

                e.preventDefault();

                addDocuments(e.dataTransfer.files);
              }}
            >

              <UploadCloud size={40} />

              <strong>
                Glissez-déposez vos documents
              </strong>

              <span>
                ou cliquez pour parcourir vos fichiers
              </span>

              <small>
                PDF, DOC, DOCX — Max. 10 Mo par fichier
              </small>

              <input
                type="file"
                accept=".pdf,.doc,.docx"
                multiple
                hidden

                onChange={e => {

                  addDocuments(e.target.files);

                  e.target.value = "";
                }}
              />

            </label>

            {/* ERREURS DES DOCUMENTS */}

            {fileError && (

              <p className="m1-form-error">
                {fileError}
              </p>

            )}

            {/* LISTE DES DOCUMENTS */}

            <div className="m1-documents-list">

              {documents.map((file, index) => (

                <div
                  className="m1-document-card"
                  key={index}
                >

                  <div className="m1-document-icon">

                    <FileText size={25} />

                  </div>

                  <div className="m1-document-info">

                    <strong>{file.name}</strong>

                    <span>
                      {(file.size / 1024).toFixed(1)} Ko
                    </span>

                    <span className="m1-file-ready">
                      Document sélectionné
                    </span>

                  </div>

                  <Check
                    size={20}
                    color="#16a34a"
                  />

                  <button
                    type="button"
                    className="m1-remove-document"
                    onClick={() => removeDocument(index)}
                    aria-label="Supprimer le document"
                  >

                    <Trash2 size={18} />

                  </button>

                </div>

              ))}

            </div>

            {/* VALIDATION DES OBJECTIFS */}

            {!form.objectives.trim() &&
             documents.length === 0 && (

              <p className="m1-form-error">

                Une description ou un document
                scientifique est obligatoire.

              </p>

            )}

            {/* BUDGET ESTIME */}

            <BudgetLines form={form} setForm={setForm} />

            <label>Budget estimé (DA) *</label>

            <input
              type="number"
              name="budget"
              readOnly={(form.budgetLines || []).length > 0}
              min="0"
              value={form.budget}
              onChange={handleChange}
              placeholder="Ex : 50000"
            />

            {Number(form.budget) < 0 && (

              <p className="m1-form-error">

                Le budget ne peut pas être négatif.

              </p>

            )}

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
                {" "}{form.type}
              </p>

              <p>
                <strong>Organisateur :</strong>
                {" "}{form.organizer}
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
                <strong>Objectifs :</strong>
                {" "}
                {form.objectives ||
                  "Voir les documents joints."}
              </p>

              <p>
                <strong>Budget demandé :</strong>
                {" "}
                {Number(form.budget)
                  .toLocaleString("fr-FR")} DA
              </p>

              <p>
                <strong>Documents joints :</strong>
                {" "}{documents.length}
              </p>

            </div>

            {/* DOCUMENTS DU RECAPITULATIF */}

            {documents.map((file, index) => (

              <div
                className="m1-document-card"
                key={index}
              >

                <div className="m1-document-icon">

                  <FileText size={25} />

                </div>

                <div className="m1-document-info">

                  <strong>{file.name}</strong>

                  <span>
                    {(file.size / 1024).toFixed(1)} Ko
                  </span>

                </div>

                <Check
                  size={20}
                  color="#16a34a"
                />

              </div>

            ))}

            <div className="m1-submit-info">

              <strong>Soumission du dossier</strong>

              <p>
                Votre manifestation sera enregistrée
                avec le statut En attente N2.
              </p>

              <small>
                Transmission à la faculté via Django. Les pièces jointes ne sont pas prises en charge.
              </small>

            </div>

          </div>

        )}

        {/* MESSAGES */}

        {message && (

          <div className="m1-form-message">

            {message}

          </div>

        )}

        {/* BOUTONS DE NAVIGATION */}

        <div className="m1-form-actions">

          {step > 0 && (

            <button
              type="button"
              className="m1-secondary-btn"
              onClick={() => setStep(step - 1)}
            >

              <ArrowLeft size={18} />

              Précédent

            </button>

          )}

          <button type="button" className="m1-secondary-btn" onClick={onCancel}>
            Annuler
          </button>

          {(
            <>
              <button type="button" className="m1-secondary-btn" onClick={saveDraft} disabled={saving}>
                <Save size={18} /> Brouillon
              </button>
              <button type="button" className="m1-secondary-btn" onClick={loadDraft}>
                Restaurer
              </button>
            </>
          )}

          {step < 3 ? (

            <button
              type="button"
              className="m1-create-btn"
              disabled={!isValid()}
              onClick={() => {

                setStep(step + 1);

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
              onClick={submitEvent}
      cl        disabled={saving || !isValid(0) || !isValid(1) || !isValid(2)}
            >

              <Send size={18} />

              {isEditing ? "Soumettre à nouveau" : "Soumettre à N2"}

            </button>

          )}

        </div>

      </form>

    </section>
  );
}

export default CreateEvent;
