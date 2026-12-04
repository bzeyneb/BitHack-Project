import hashlib
import re
import unicodedata

from pypdf import PdfReader
from rest_framework.exceptions import ValidationError

from .pdf_security import MAX_PDF_SIZE, MAX_PDF_PAGES


def calculate_sha256(uploaded_file):
    """
    Calculate the SHA-256 fingerprint of a PDF.
    """

    sha256 = hashlib.sha256()

    try:
        uploaded_file.seek(0)

        for chunk in uploaded_file.chunks():
            sha256.update(chunk)

        return sha256.hexdigest()

    finally:
        uploaded_file.seek(0)


def normalize_text(text):
    """
    Normalize text for case-insensitive and
    accent-insensitive identity matching.
    """

    text = unicodedata.normalize("NFKD", text)

    text = "".join(
        char for char in text
        if not unicodedata.combining(char)
    )

    text = text.casefold()

    text = re.sub(r"\s+", " ", text)

    return text.strip()


def contains_identity(text, identity):
    """
    Search for a complete identity expression.
    """

    identity = normalize_text(identity)

    if not identity:
        return False

    pattern = (
        r"(?<!\w)"
        + re.escape(identity)
        + r"(?!\w)"
    )

    return bool(re.search(pattern, text))


def extract_pdf_text(uploaded_file):
    """
    Extract readable text from an anonymous PDF.
    """

    try:
        if uploaded_file.size > MAX_PDF_SIZE:
            raise ValidationError(
                "La taille maximale du PDF est de 10 Mo."
            )

        uploaded_file.seek(0)

        reader = PdfReader(uploaded_file)

        if reader.is_encrypted:
            raise ValidationError(
                "Le PDF anonyme ne doit pas être protégé "
                "par un mot de passe."
            )

        if not reader.pages:
            raise ValidationError(
                "Le PDF anonyme est vide."
            )

        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValidationError(
                "Le PDF ne doit pas dépasser 100 pages."
            )

        pages = []

        for page in reader.pages:
            pages.append(page.extract_text() or "")

        text = "\n".join(pages)

        if not text.strip():
            raise ValidationError(
                "Impossible de vérifier l'anonymat : "
                "aucun texte lisible n'a été détecté. "
                "Veuillez fournir un PDF contenant du texte."
            )

        return text

    except ValidationError:
        raise

    except Exception as exc:
        raise ValidationError(
            "Impossible d'analyser le PDF anonyme."
        ) from exc

    finally:
        uploaded_file.seek(0)


def analyze_anonymity(
    *,
    original_file,
    anonymous_file,
    authors
):
    """
    Detect potential identity leaks before submission.
    """

    # 1. Compare original file fingerprints

    original_hash = calculate_sha256(original_file)
    anonymous_hash = calculate_sha256(anonymous_file)

    identical_files = original_hash == anonymous_hash

    # 2. Extract anonymous PDF text

    text = normalize_text(
        extract_pdf_text(anonymous_file)
    )

    # 3. Detect declared author identities

    findings = []

    for index, author in enumerate(authors, start=1):

        full_name = author.get("full_name", "").strip()
        email = author.get("email", "").strip()
        institution = author.get("institution")

        # Detect full author name

        if (
            len(full_name.split()) >= 2
            and contains_identity(text, full_name)
        ):
            findings.append({
                "type": "AUTHOR_NAME",
                "author_order": index,
                "severity": "HIGH",
                "message": (
                    f"Le nom de l'auteur {index} "
                    "a été détecté dans le PDF anonyme."
                )
            })

        # Detect author email

        if email and contains_identity(text, email):
            findings.append({
                "type": "AUTHOR_EMAIL",
                "author_order": index,
                "severity": "HIGH",
                "message": (
                    f"L'adresse e-mail de l'auteur {index} "
                    "a été détectée dans le PDF anonyme."
                )
            })

        # Detect declared institution

        institution_name = (
            institution.name if institution else ""
        )

        if (
            institution_name
            and contains_identity(text, institution_name)
        ):
            findings.append({
                "type": "AUTHOR_AFFILIATION",
                "author_order": index,
                "severity": "MEDIUM",
                "message": (
                    f"L'affiliation de l'auteur {index} "
                    "a été détectée dans le PDF anonyme."
                )
            })

    # 4. Detect identical documents

    if identical_files:
        findings.insert(0, {
            "type": "IDENTICAL_FILES",
            "severity": "HIGH",
            "message": (
                "Le PDF original et le PDF anonyme "
                "sont identiques."
            )
        })

    # 5. Determine the overall risk level

    if any(
        item["severity"] == "HIGH"
        for item in findings
    ):
        risk_level = "HIGH"

    elif findings:
        risk_level = "MEDIUM"

    else:
        risk_level = "LOW"

    return {
        "identical_files": identical_files,
        "risk_level": risk_level,
        "findings_count": len(findings),
        "findings": findings
    }