
from io import BytesIO
from uuid import uuid4

from pypdf import PdfReader, PdfWriter
from django.core.files.base import ContentFile
from rest_framework.exceptions import ValidationError


MAX_PDF_SIZE = 10 * 1024 * 1024
MAX_PDF_PAGES = 100


def sanitize_anonymous_pdf(uploaded_file):
    """
    Remove common identity-related metadata and annotations
    from an anonymized scientific PDF.
    """

    try:
        # 1. Validate file size
        if uploaded_file.size > MAX_PDF_SIZE:
            raise ValidationError(
                "La taille maximale du PDF est de 10 Mo."
            )

        uploaded_file.seek(0)

        # 2. Read PDF
        reader = PdfReader(uploaded_file)

        # 3. Reject encrypted PDFs
        if reader.is_encrypted:
            raise ValidationError(
                "Les fichiers PDF protégés par mot de passe "
                "ne sont pas autorisés."
            )

        # 4. Validate number of pages
        if len(reader.pages) == 0:
            raise ValidationError(
                "Le document PDF est vide."
            )

        if len(reader.pages) > MAX_PDF_PAGES:
            raise ValidationError(
                "Le PDF ne doit pas dépasser 100 pages."
            )

        # 5. Create a new PDF
        writer = PdfWriter()

        for page in reader.pages:

            # Exclude annotations and page-level metadata
            writer.add_page(
                page,
                excluded_keys=[
                    "/Annots",
                    "/Metadata",
                    "/PieceInfo",
                    "/AA"
                ]
            )

        # 6. Remove document metadata
        writer.metadata = None

        # 7. Generate sanitized PDF
        output = BytesIO()
        writer.write(output)

        content = output.getvalue()

        if len(content) > MAX_PDF_SIZE:
            raise ValidationError(
                "Le PDF traité dépasse la taille maximale."
            )

        # 8. Generate a random filename
        filename = f"{uuid4().hex}.pdf"

        return ContentFile(
            content,
            name=filename
        )

    except ValidationError:
        raise

    except Exception as exc:
        raise ValidationError(
            "Le fichier PDF est invalide ou ne peut pas "
            "être traité."
        ) from exc

    finally:
        uploaded_file.seek(0)
