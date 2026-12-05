
import { useEffect, useRef, useState } from "react";

import {
  getEventDocuments,
  uploadEventDocument,
  deleteEventDocument,
  downloadEventDocument,
  previewEventDocument,
} from "./api";

import "./DocumentUpload.css";

const MAX_DOCUMENTS = 5;
const MAX_FILE_SIZE = 10 * 1024 * 1024;

const CATEGORIES = [
  { value: "DOSSIER", label: "Dossier scientifique" },
  { value: "ANNOUNCEMENT", label: "Annonce officielle" },
  { value: "PROGRAMME", label: "Programme prévisionnel" },
  { value: "BUDGET", label: "Justificatif budgétaire" },
  { value: "CALL", label: "Appel à communications" },
  { value: "OTHER", label: "Autre document" },
];

function formatFileSize(size) {
  if (size < 1024) return `${size} octets`;

  if (size < 1024 * 1024) {
    return `${(size / 1024).toFixed(1)} Ko`;
  }

  return `${(size / (1024 * 1024)).toFixed(2)} Mo`;
}

function formatDate(value) {
  if (!value) return "";

  return new Date(value).toLocaleString("fr-FR", {
    timeZone: "Africa/Algiers",
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export default function DocumentUpload(props) {
  return <DocumentPanel key={props.eventId ?? "new"} {...props} />;
}

function DocumentPanel({
  eventId,
  readOnly = false,
  onDocumentsChange,
}) {
  const [documents, setDocuments] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [category, setCategory] = useState("DOSSIER");
  const [loading, setLoading] = useState(Boolean(eventId));
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const inputRef = useRef(null);
  const busyRef = useRef(false);
  const callbackRef = useRef(onDocumentsChange);

  useEffect(() => {
    callbackRef.current = onDocumentsChange;
  }, [onDocumentsChange]);

  const busy = uploading || deletingId !== null;
  const limitReached = documents.length >= MAX_DOCUMENTS;

  // Charger les documents déjà enregistrés
  useEffect(() => {
    let active = true;

    if (!eventId) {
      setLoading(false);
      callbackRef.current?.([]);
      return;
    }

    async function loadDocuments() {
      setLoading(true);
      setError("");

      try {
        const result = await getEventDocuments(eventId);

        if (!Array.isArray(result)) {
          throw new Error("Réponse documentaire invalide.");
        }

        if (active) {
          setDocuments(result);
          callbackRef.current?.(result);
        }
      } catch (err) {
        if (active) {
          setError(
            err.message || "Impossible de charger les documents."
          );
        }
      } finally {
        if (active) setLoading(false);
      }
    }

    loadDocuments();

    return () => {
      active = false;
    };
  }, [eventId]);

  function updateDocuments(nextDocuments) {
    setDocuments(nextDocuments);
    callbackRef.current?.(nextDocuments);
  }

  // Vérification du fichier sélectionné
  function selectFile(file) {
    if (readOnly || busy || loading || limitReached) return;

    setError("");
    setSuccess("");
    setSelectedFile(null);

    if (!file) return;

    if (!/\.(pdf|doc|docx)$/i.test(file.name)) {
      setError("Formats autorisés : PDF, DOC et DOCX.");
      return;
    }

    if (file.size === 0) {
      setError("Le fichier sélectionné est vide.");
      return;
    }

    if (file.size > MAX_FILE_SIZE) {
      setError("La taille maximale est de 10 Mo par fichier.");
      return;
    }

    setSelectedFile(file);
  }

  // Glisser-déposer
  function handleDrop(e) {
    e.preventDefault();
    setDragging(false);

    if (readOnly || busy || loading || limitReached) return;

    if (e.dataTransfer.files.length > 1) {
      setError("Veuillez sélectionner un fichier à la fois.");
      return;
    }

    selectFile(e.dataTransfer.files[0]);
  }

  // Upload vers Django et PostgreSQL
  async function handleUpload() {
    if (
      readOnly ||
      busyRef.current ||
      loading ||
      !selectedFile ||
      limitReached
    ) return;

    if (!eventId) {
      setError("Enregistrez d'abord votre manifestation en brouillon.");
      return;
    }

    busyRef.current = true;
    setUploading(true);
    setError("");
    setSuccess("");

    try {
      const response = await uploadEventDocument(
        eventId,
        selectedFile,
        category
      );

      if (!response?.document?.id) {
        throw new Error("Réponse documentaire invalide.");
      }

      updateDocuments([
        response.document,
        ...documents,
      ]);

      setSelectedFile(null);

      if (inputRef.current) {
        inputRef.current.value = "";
      }

      setSuccess("Document enregistré avec succès.");
    } catch (err) {
      setError(err.message || "Échec du téléversement.");
    } finally {
      busyRef.current = false;
      setUploading(false);
    }
  }

  // Supprimer un document
  async function handleDelete(doc) {
    if (readOnly || busyRef.current || loading) return;

    const confirmed = window.confirm(
      `Supprimer définitivement "${doc.original_name}" ?`
    );

    if (!confirmed) return;

    busyRef.current = true;
    setDeletingId(doc.id);
    setError("");
    setSuccess("");

    try {
      await deleteEventDocument(eventId, doc.id);

      updateDocuments(
        documents.filter(item => item.id !== doc.id)
      );

      setSuccess("Document supprimé avec succès.");
    } catch (err) {
      setError(err.message || "Impossible de supprimer le document.");
    } finally {
      busyRef.current = false;
      setDeletingId(null);
    }
  }

  return (
    <section className="edoc-panel">

      {/* En-tête */}

      <div className="edoc-header">
        <div>
          <h3>Dossier documentaire</h3>

          <p>
            {readOnly
              ? "Consultez les pièces justificatives de la manifestation."
              : "Ajoutez les documents nécessaires à la validation de votre manifestation."}
          </p>
        </div>

        <span className="edoc-counter">
          {documents.length} / {MAX_DOCUMENTS}
        </span>
      </div>

      {/* Messages */}

      {error && (
        <div className="edoc-error" role="alert">
          {error}
        </div>
      )}

      {success && (
        <div className="edoc-success" role="status">
          {success}
        </div>
      )}

      {/* Information brouillon */}

      {!eventId && !readOnly && (
        <div className="edoc-info">
          Enregistrez d'abord votre manifestation en brouillon
          pour pouvoir ajouter ses documents.
        </div>
      )}

      {/* Zone de téléversement */}

      {!readOnly && eventId && !limitReached && (
        <>
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.doc,.docx"
            hidden
            disabled={busy || loading}
            onChange={e => {
              selectFile(e.target.files?.[0]);
              e.target.value = "";
            }}
          />

          <div
            className={`edoc-dropzone ${
              dragging ? "edoc-dragging" : ""
            }`}
            onDragOver={e => {
              e.preventDefault();
              if (!busy && !loading) setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={handleDrop}
          >
            <div className="edoc-upload-icon">↑</div>

            <strong>Glissez-déposez votre document</strong>

            <p>ou sélectionnez un fichier depuis votre ordinateur</p>

            <button
              type="button"
              className="edoc-btn edoc-btn-primary"
              disabled={busy || loading}
              onClick={() => inputRef.current?.click()}
            >
              Parcourir les fichiers
            </button>

            <small>PDF, DOC, DOCX — 10 Mo maximum</small>
          </div>

          {/* Fichier sélectionné */}

          {selectedFile && (
            <div className="edoc-selection">
              <div className="edoc-selected-name">
                <strong>{selectedFile.name}</strong>

                <small>
                  {formatFileSize(selectedFile.size)}
                </small>
              </div>

              <label>
                Catégorie du document

                <select
                  value={category}
                  disabled={busy}
                  onChange={e => setCategory(e.target.value)}
                >
                  {CATEGORIES.map(item => (
                    <option
                      key={item.value}
                      value={item.value}
                    >
                      {item.label}
                    </option>
                  ))}
                </select>
              </label>

              <div className="edoc-actions">
                <button
                  type="button"
                  className="edoc-btn edoc-btn-secondary"
                  disabled={busy}
                  onClick={() => setSelectedFile(null)}
                >
                  Annuler
                </button>

                <button
                  type="button"
                  className="edoc-btn edoc-btn-primary"
                  disabled={busy}
                  onClick={handleUpload}
                >
                  {uploading
                    ? "Téléversement en cours..."
                    : "Ajouter le document"}
                </button>
              </div>
            </div>
          )}
        </>
      )}

      {!readOnly && limitReached && (
        <div className="edoc-info">
          Nombre maximal de documents atteint.
        </div>
      )}

      {/* Liste des documents */}

      <div className="edoc-list">

        {loading && (
          <p>Chargement des documents...</p>
        )}

        {!loading && !error && documents.length === 0 && (
          <div className="edoc-empty">
            Aucun document enregistré.
          </div>
        )}

        {documents.map(doc => {
          const isPDF = doc.mime_type === "application/pdf";

          return (
            <article className="edoc-file" key={doc.id}>

              <div
                className={`edoc-file-icon ${
                  isPDF ? "edoc-pdf" : "edoc-word"
                }`}
              >
                {isPDF ? "PDF" : "DOC"}
              </div>

              <div className="edoc-file-details">

                <strong>{doc.original_name}</strong>

                <span className="edoc-category">
                  {doc.category_label || doc.category}
                </span>

                <small>
                  {formatFileSize(doc.file_size)}
                  {" · "}
                  {formatDate(doc.uploaded_at)}
                </small>

                <small>
                  Ajouté par {doc.uploaded_by_name}
                </small>

              </div>

              <div className="edoc-actions">

                {isPDF && (
                  <button
                    type="button"
                    className="edoc-btn edoc-btn-secondary"
                    onClick={() =>
                      previewEventDocument(eventId, doc.id)
                    }
                  >
                    Consulter
                  </button>
                )}

                <button
                  type="button"
                  className="edoc-btn edoc-btn-secondary"
                  onClick={() =>
                    downloadEventDocument(eventId, doc.id)
                  }
                >
                  Télécharger
                </button>

                {!readOnly && (
                  <button
                    type="button"
                    className="edoc-btn edoc-btn-danger"
                    disabled={busy}
                    onClick={() => handleDelete(doc)}
                  >
                    {deletingId === doc.id
                      ? "Suppression..."
                      : "Supprimer"}
                  </button>
                )}

              </div>

            </article>
          );
        })}
      </div>

      {/* Règle de soumission */}

      {!readOnly && (
        <div className="edoc-footer">
          <span
            className={
              documents.length > 0
                ? "edoc-ready"
                : "edoc-required"
            }
          >
            {documents.length > 0
              ? "✓ Pièces justificatives présentes"
              : "Au moins un document est obligatoire avant la soumission."}
          </span>
        </div>
      )}

    </section>
  );
}
