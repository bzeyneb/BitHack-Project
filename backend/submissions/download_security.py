
from django.core import signing
from rest_framework.exceptions import PermissionDenied


DOWNLOAD_TOKEN_SALT = "m3.secure.pdf.download.v1"

DOWNLOAD_TOKEN_MAX_AGE = 300


def generate_download_token(*, user_id, assignment_id):

    payload = {
        "user_id": user_id,
        "assignment_id": assignment_id,
        "purpose": "anonymous_pdf"
    }

    return signing.dumps(
        payload,
        salt=DOWNLOAD_TOKEN_SALT
    )


def verify_download_token(*, token, user_id, assignment_id):

    try:

        payload = signing.loads(
            token,
            salt=DOWNLOAD_TOKEN_SALT,
            max_age=DOWNLOAD_TOKEN_MAX_AGE
        )

    except signing.SignatureExpired as exc:

        raise PermissionDenied(
            "Le lien de téléchargement a expiré."
        ) from exc

    except signing.BadSignature as exc:

        raise PermissionDenied(
            "Le lien de téléchargement est invalide."
        ) from exc

    expected_payload = {
        "user_id": user_id,
        "assignment_id": assignment_id,
        "purpose": "anonymous_pdf"
    }

    if payload != expected_payload:

        raise PermissionDenied(
            "Vous n'êtes pas autorisé à utiliser ce lien."
        )

    return True
